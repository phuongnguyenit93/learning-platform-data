# Thêm gói tính năng sổ tay bằng Play Billing trong môi trường thử

Một ứng dụng Android viết bằng **Kotlin và Jetpack Compose** cho phép người dùng tạo ghi chú, lưu dữ liệu ngoại tuyến bằng **Room**, đồng bộ bằng **WorkManager** và đăng nhập vào nhiều tài khoản. Nhóm sản phẩm muốn thử bán thêm một **gói nâng cấp sổ tay**: sau khi mua, tài khoản được mở khả năng xuất PDF nhiều trang và quản lý nhiều mẫu ghi chú. Việc tạo một nút “Mua” trong Compose khá dễ; phần khó là bảo đảm giao dịch chỉ được xử lý **đúng một lần**, quyền sử dụng chỉ xuất hiện khi **Google Play xác nhận giao dịch hợp lệ**, và việc mở khóa vẫn đúng sau khi ứng dụng bị đóng, mất mạng hoặc đổi tài khoản.

Bài học thuộc chương **Giao dịch mở rộng**, tập trung vào **Google Play Billing trong môi trường thử nghiệm** chứ không hướng dẫn thu tiền thật hoặc phát hành sản phẩm kiếm tiền ngay. Ta sẽ thiết lập sản phẩm thử trong Play Console, kết nối BillingClient, truy vấn thông tin gói, khởi chạy giao diện thanh toán của Google Play, xử lý trạng thái `PENDING/PURCHASED`, xác minh bằng backend, xác nhận giao dịch (acknowledge), và đồng bộ trạng thái quyền sử dụng vào Room để Compose quan sát. Các đoạn Kotlin minh họa **kiến trúc và API**; trước khi build cần thống nhất phiên bản Google Play Billing Library, Gradle và API backend thực tế.

## 1. Mục tiêu học tập và dữ kiện ví dụ

Sau bài học, bạn có thể:

1. Giải thích vai trò của **Play Console**, **Google Play Billing Library**, **Google Play Developer API**, backend của ứng dụng và repository quyền sử dụng (*entitlement*).
2. Chọn đúng mô hình **one-time product không tiêu hao (non-consumable)** cho một gói mở khóa tính năng bền, phân biệt với consumable và subscription.
3. Tạo một `productId` ổn định, cấu hình gói trong Play Console, phân biệt tài khoản **license tester** với tài khoản dùng để truy cập **internal testing track**.
4. Kết nối `BillingClient`, truy vấn `ProductDetails` và đưa **giá/đơn vị tiền tệ đã địa phương hóa** do Google Play cung cấp lên UI thay vì tự viết giá cố định.
5. Khởi chạy `launchBillingFlow()` từ thao tác chủ động của người dùng và xử lý đúng các mã `BillingResponseCode`, kể cả hủy giao dịch.
6. Phân biệt `Purchase.PurchaseState.PENDING` với `PURCHASED`: **không mở khóa hoặc acknowledge khi còn pending**.
7. Xác minh `purchaseToken` bằng backend/Google Play Developer API, lưu entitlement bền theo **đúng tài khoản ứng dụng**, và acknowledge giao dịch đã xử lý hợp lệ.
8. Dùng `queryPurchasesAsync()` để đối soát khi callback mất, Room/StateFlow để trình bày trạng thái offline, và WorkManager để retry những thao tác mạng được phép.
9. Kiểm thử trong Play testing environment với tài khoản test, sản phẩm test và tình huống hoàn tiền/thu hồi quyền, không lấy screenshot nút mua làm bằng chứng đã mua thành công.

**Dữ kiện cố định trong ví dụ**:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Application ID | `com.example.notes` |
| Product ID trên Google Play | `notebook_pro` |
| Loại sản phẩm | `INAPP` — gói **mua một lần, không tiêu hao** |
| Tên hiển thị | “Sổ tay Pro” |
| Tính năng mở khóa | Xuất PDF nhiều trang và mẫu ghi chú nâng cao |
| Tài khoản ứng dụng ban đầu | `acct-A` |
| Tài khoản thứ hai để thử đổi phiên | `acct-B` |
| Trạng thái trước khi mua | `NOT_OWNED` |
| Trạng thái sau khi backend xác minh hợp lệ | `ACTIVE` |
| Tài khoản Google Play mua | Tài khoản **license tester** được cấu hình trong Play Console |

Đây là **kịch bản học tập**, không có sản phẩm/giá bán thật. Product ID `notebook_pro` phải được tạo và kích hoạt đúng trong Play Console của chính ứng dụng nếu muốn thử tích hợp trên thiết bị; chỉ viết chuỗi đó trong code không làm Google Play tự tạo sản phẩm. Nếu sản phẩm thực tế có chính sách chuyển quyền qua nhiều tài khoản, cần quyết định ở backend; bài này **không cho phép tự động chuyển entitlement từ acct-A sang acct-B**.

## 2. Chọn loại hàng hóa trước khi viết BillingClient

Google Play phân biệt **sản phẩm mua một lần** và **gói đăng ký**. Với tính năng có thể mở khóa lâu dài bằng một lần trả tiền, một **non-consumable one-time product** thường phù hợp hơn “đăng ký hàng tháng”.

| Mô hình | Ví dụ trong app ghi chú | Cách hiểu | Quy tắc xử lý |
| --- | --- | --- | --- |
| **One-time non-consumable** | Mở khóa tính năng Pro một lần. | Quyền sử dụng không tự mất vì đã “dùng xong” một lần. | Xác minh purchase, cấp entitlement và **acknowledge**, **không consume**. |
| One-time consumable | 10 lượt xử lý ảnh AI tính phí theo lượt. | Số lượt có thể dùng hết và mua lại. | Cần ledger lượt dùng; xác minh rồi consume đúng thời điểm/theo contract. |
| Subscription | Đồng bộ đa thiết bị hoặc dịch vụ premium trả phí theo kỳ. | Có thời hạn, gia hạn, pause/cancel/grace/hold tùy thiết lập. | Xác minh trạng thái thuê bao bằng API và lifecycle subscription riêng; không suy từ ví dụ non-consumable. |
| Tính năng miễn phí | Lưu ghi chú và tìm kiếm cơ bản. | Không có giao dịch Google Play. | Không tự yêu cầu Billing/Play account để dùng phần miễn phí. |

**Trong bài này**: `notebook_pro` là **non-consumable**. Vì vậy **không** gọi `consumeAsync()` chỉ để “cho phép người dùng mua lại khi test”, bởi điều đó đổi ngữ nghĩa sản phẩm và có thể làm mất trạng thái sở hữu. Muốn thử nhiều giao dịch độc lập, sử dụng công cụ quản lý test purchases/hoàn tiền và tài khoản test theo hướng dẫn Play Console; không phá hợp đồng của sản phẩm thực.

### 2.1. Đừng mở khóa theo giá hoặc tên hiển thị

Quyền sử dụng phải gắn với **product ID ổn định** và kết quả xác minh giao dịch. Không dùng:

- Giá hiển thị “29.000 ₫” làm điều kiện `isPro=true`.
- Tên “Sổ tay Pro” được trả về làm khóa kỹ thuật.
- Một boolean `paid=true` gửi từ UI.
- Một `purchaseToken` chưa kiểm tra với Google Play.
- Chỉ sự kiện `BillingResponseCode.OK` của `launchBillingFlow()` mà không có purchase/verification.

Giá có thể thay đổi theo lãnh thổ, ưu đãi, thuế và cấu hình Console. **UI hiển thị giá từ ProductDetails**, backend cấp quyền từ trạng thái purchase và product ID hợp lệ.

### 2.2. Phân biệt tài khoản Google Play và tài khoản ứng dụng

App có thể cho user đăng nhập `acct-A`, trong khi giao diện thanh toán sử dụng một tài khoản Google Play đang đăng nhập trên thiết bị. Hai identity **không phải cùng hệ thống**:

- Google Play quyết định tài khoản Play nào trả tiền.
- Backend ứng dụng quyết định entitlement được gắn với user/account nội bộ nào.
- Một máy có thể có nhiều Google account; không suy `acct-A` từ email của Play.
- Không lấy accountId do client tự gửi làm **bằng chứng duy nhất** để chuyển quyền mua; backend phải dùng session đã xác thực và chính sách liên kết purchase token.
- Nếu user đổi từ `acct-A` sang `acct-B` trong lúc Play UI đang mở, callback đến muộn không được mở khóa cho B.

Trong mô hình ví dụ, entitlement được cấp cho **acct-A đã xác thực ở lúc bắt đầu và lúc liên kết giao dịch**. Chính sách hoàn tiền, khôi phục mua hàng và liên kết khi đổi account sẽ được trình bày riêng, vì token Google Play và entitlement backend không đồng nghĩa.

## 3. Luồng kiến trúc: Play ghi nhận mua hàng, backend cấp quyền

```text
                        ỨNG DỤNG ANDROID
Compose màn gói Pro
     │ ViewModel
     ▼
BillingRepository ───── queryProductDetailsAsync ────► Google Play
     │                       │ tên, giá, offer
     ▼                       ▼
UI hiển thị giá Play     Người dùng bấm "Mua"
     │
     ▼
Activity + launchBillingFlow(product/offer)
     │
     ▼
Google Play purchase UI
     │
     ├── USER_CANCELED ──► UI giữ trạng thái chưa sở hữu
     ├── PENDING ────────► UI "Đang chờ thanh toán"
     └── PURCHASED ─────► purchaseToken được trả về
                                │
                                ▼
                      Backend /purchase/verify
                                │ session app của acct-A
                                ▼
                  Google Play Developer API
                    xác minh token/product/state
                                │
                                ▼
                  Backend ghi entitlement ACTIVE
                    và xử lý acknowledge an toàn
                                │
                                ▼
                   App nhận trạng thái từ backend
                                │
                                ▼
                    Room cache / StateFlow
                                │
                                ▼
                 Compose bật tính năng Sổ tay Pro
```

**Ranh giới tin cậy:** app Android nhận callback từ Google Play nhưng vẫn là **client không đáng tin cậy** theo mô hình bảo mật server. Client không tự cấp entitlement có giá trị kinh tế vĩnh viễn chỉ vì nhận `purchaseToken`. Backend cần gọi Google Play Developer API với **thông tin xác thực máy chủ**, kiểm tra package/product/token/purchase state và ghi nhận quyền sử dụng idempotent.

### 3.1. Các trạng thái cần tách riêng

| Trạng thái giao diện | Ý nghĩa | Có mở khóa Pro không? |
| --- | --- | --- |
| `NOT_OWNED` | Backend chưa ghi nhận entitlement hợp lệ. | Không. |
| `STORE_UNAVAILABLE` | Chưa kết nối được Google Play, chưa tải ProductDetails. | Không tự mở; user có thể dùng tính năng miễn phí. |
| `PURCHASE_PENDING` | Play trả `PENDING`, thanh toán chưa hoàn tất. | **Không**. |
| `VERIFYING` | Play trả PURCHASED, backend đang xác minh. | Không mở bằng token chưa xác minh. |
| `ACTIVE` | Backend đã xác minh và gắn entitlement hợp lệ cho account. | Có, theo chính sách online/offline rõ ràng. |
| `REVOKED` | Backend xác định hoàn tiền/thu hồi/hủy quyền. | Không. |
| `WAITING_NETWORK` | Chưa xác minh được do mất mạng. | Giữ trạng thái đang chờ; không biến thành ACTIVE mới. |

**Một luồng đúng không đồng nhất `PURCHASED` từ thiết bị với `ACTIVE` của backend.** Thêm bước xác minh có thể làm UX chậm hơn nhưng tránh việc mở khóa sai khi token bị phát lại, giao dịch chưa thanh toán hoặc app-account bị thay đổi.

### 3.2. Hai cấp dữ liệu bền

- **Google Play** là nguồn giao dịch và trạng thái mua hàng theo nền tảng.
- **Backend ứng dụng** là nguồn chân lý về quyền sử dụng và tài khoản app được cấp quyền.
- **Room** chỉ cache trạng thái để hiển thị/offline và tránh UI nhấp nháy; nó **không tự xác minh purchase**.
- **WorkManager** giúp retry/sync khi cần nhưng không phải nguồn cấp entitlement.

Nếu server báo REVOKED trong lần đồng bộ mới, cache ACTIVE cũ không được phép luôn ghi đè quyền đã thu hồi. Cần version/timestamp trạng thái từ backend và chính sách offline có giới hạn.

## 4. Chuẩn bị môi trường Play Console và tài khoản thử

Để thử giao dịch thật qua Google Play Billing, code Android **không đủ**. Cần tạo ứng dụng tương ứng trong **Google Play Console**, cấu hình sản phẩm và đưa tester vào môi trường kiểm thử. Mục tiêu của phần này là **test purchases**, không thu tiền thật từ người dùng.

### 4.1. Phân biệt hai danh sách tester

| Thành phần | Mục đích | Có tự thay thế thành phần còn lại không? |
| --- | --- | --- |
| **Internal testing track** (hoặc track test phù hợp) | Phân phối bản APK/AAB cụ thể qua Google Play tới tester được chỉ định. | Không tự bảo đảm tài khoản test không bị tính tiền thật. |
| **License testing** | Chỉ định tài khoản Google thử giao dịch Billing theo cơ chế test của Google Play. | Không tự cấp quyền cài một bản app trong track giới hạn. |
| **Product configuration** | Định nghĩa `notebook_pro` là sản phẩm INAPP, các purchase option/offer và giá vùng. | Không tự tạo Activity/UX mua trong ứng dụng. |
| **Play Developer API access** | Cho backend có quyền tra cứu/acknowledge giao dịch. | Không thay thế BillingClient trong app khi user bấm mua. |

**Cách thiết lập an toàn nhất cho bài thực hành:** dùng cùng một tài khoản Google thử nghiệm được thêm vào **license testing** và **được phép truy cập internal test track**. Cài bản ứng dụng từ đường dẫn tham gia test qua Google Play trên thiết bị đủ điều kiện, sau đó nhìn kỹ nhãn/hành vi thanh toán test trước khi xác nhận. Một tài khoản chỉ thuộc track test nhưng **không** thuộc license testing có thể gặp giao dịch **thực**, tùy điều kiện và cấu hình.

### 4.2. Danh sách cấu hình trước khi mở màn mua

1. **Application ID:** tạo ứng dụng trên Play Console có package name khớp `com.example.notes` của bản build; không dùng package của ứng dụng khác để test.
2. **Signing/build:** cấu hình AAB hoặc build phát qua Play theo yêu cầu track và chữ ký tương ứng. Bản từ Android Studio có package cùng tên nhưng cài khác nguồn có thể không cho trải nghiệm Billing giống bản Play; dùng **bản Play-distributed** để kiểm tra end-to-end.
3. **Internal testing:** tạo release thử, thêm tester, nhận quyền tham gia track qua opt-in link, xác nhận thiết bị dùng đúng account Google.
4. **One-time product:** vào phần monetization/sản phẩm mua một lần, tạo `notebook_pro`; cấu hình tên/mô tả/giá/purchase option hoặc offer tương ứng, đưa trạng thái sản phẩm tới mức **có thể bán trong môi trường test** theo Console.
5. **License testers:** thêm email Google thử nghiệm đúng mục; nếu thay đổi thành viên hoặc sản phẩm, có thể có **độ trễ phân phối cấu hình**. Không chỉnh product ID trong code để “chữa” khi còn đang propagate.
6. **Dịch vụ Google Play:** thiết bị có Google Play Store/Play services phù hợp, Play account đã đăng nhập và kết nối mạng.
7. **Backend test:** cấu hình service account/quyền Google Play Developer API theo nguyên tắc quyền tối thiểu; **không nhúng service-account JSON vào APK**.
8. **Môi trường cách ly:** sử dụng tài khoản ứng dụng thử, backend staging, dữ liệu giả và log loại bỏ token; không dùng ghi chú riêng của người thật.
9. **Kịch bản hoàn tiền/thu hồi:** xác định trước cách revoke test purchase qua công cụ hợp lệ trên Play Console, không gọi `consumeAsync()` trên non-consumable để ép demo “mua lại”.

Tên menu và cơ chế mua một lần, purchase option, offer có thể thay đổi theo phiên bản Play Console/Billing Library. Khi thao tác trên giao diện thật, đối chiếu tài liệu Google Play Billing tương ứng thay vì cố tìm một nhãn menu cũ trong ảnh hướng dẫn.

### 4.3. Kiểm tra trước nguy cơ mất tiền thật

Trước khi nhấn xác nhận mua:

- Kiểm tra **Google account đang được Play dùng**, không chỉ email đăng nhập tài khoản của app.
- Xác nhận tài khoản đó nằm trong **license testing** và track phù hợp đã cấp quyền cài.
- Xác nhận giao diện là **test purchase/test instrument** theo mô tả nền tảng. Nếu UI yêu cầu thanh toán thật, **dừng bài test**, không xem đó là thử nghiệm miễn phí.
- Không thực hiện thử nghiệm bằng thẻ thanh toán cá nhân khi mục tiêu là license testing.
- Không báo “đã thử giao dịch không mất phí” nếu chưa kiểm tra điều kiện account và màn xác nhận.

Google Play có thể cung cấp nhiều kết quả test purchase như **always approves**, **always declines**, phương án **slow/pending** hoặc kết quả dùng để giả lập hoàn tiền, tùy môi trường hiện hành. Một số nhánh xử lý chỉ xuất hiện với công cụ test hoặc phương thức thanh toán đủ điều kiện. Cần ghi **đúng test instrument được chọn** trong báo cáo, không suy từ kết quả trông có vẻ giống nhau.

### 4.4. Lỗi thường gặp ở Play Console

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy `notebook_pro` khi query. | Sai productId/type; chưa cấu hình/active; app/package/test account không phù hợp; Play config chưa cập nhật. | Kiểm tra Console, bản cài, Play account và phản hồi ProductDetails/unfetched products. |
| Màn Billing không hiện. | `BillingClient` chưa sẵn sàng, Activity sai, chưa có ProductDetails/offer hợp lệ. | Ghi BillingResult code và điều kiện connection; không “fake success”. |
| Chỉ thấy hình thức trả tiền thật. | Tài khoản đang mua chưa đúng license tester hoặc cấu hình test chưa áp dụng. | Dừng và xác minh tài khoản trước khi thao tác. |
| Tester không cài được app qua Play. | Chưa tham gia track, release chưa khả dụng hoặc sai package/account/region. | Kiểm tra opt-in/track/build có hiệu lực trước. |
| Query trả giá khác số tự điền trong UI. | Google Play áp giá/lãnh thổ/offer bản địa hóa. | Hiển thị giá Play trả về, không hard-code. |
| Product đã sửa nhưng UI còn cũ. | Cấu hình cập nhật chưa được phân phối hoặc dữ liệu kết nối/cached ProductDetails cũ. | Re-query khi cần, kiểm tra trạng thái Console và thử lại trên account test. |

Không giải quyết việc sản phẩm không trả về bằng cách tự dựng một đối tượng `ProductDetails` giả rồi gọi `launchBillingFlow()`. Điều đó làm mất ý nghĩa kiểm thử tích hợp thực sự với Google Play.

## 5. Billing Library và vòng đời kết nối

Play Billing Library thay đổi API qua các phiên bản; phải **chốt phiên bản trong dự án**, đọc release notes/migration guide rồi viết adapter tương thích. Những ví dụ sau minh họa **họ API hiện đại `BillingClient` / `ProductDetails` / `QueryProductDetailsParams`**. Nếu dùng bản có thay đổi cấu trúc kết quả truy vấn/offer, điều chỉnh kiểu dữ liệu theo **version đã khóa** trước khi biên dịch; tuyệt đối không trộn code Billing Library thế hệ cũ `SkuDetails` với mẫu `ProductDetails` rồi giả định chạy được.

### 5.1. Dependency và quyền trong manifest

```kotlin
// app/build.gradle.kts — chọn version đang được Play hỗ trợ
// và phù hợp với AGP/Kotlin/targetSdk của dự án.
dependencies {
    implementation("com.android.billingclient:billing:<billing-version>")
    implementation("androidx.activity:activity-compose:<activity-version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<lifecycle-version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<lifecycle-version>")
}
```

Các chuỗi `<...-version>` là **chỗ điền phiên bản**, không phải những tọa độ Maven có thể dùng nguyên văn. Với app sử dụng Kotlin coroutines có thể cân nhắc artifact `billing-ktx` nếu tương thích với phiên bản Billing đã chọn; không bắt buộc cho các callback ví dụ.

Quyền khai báo liên quan đến Billing:

```xml
<!-- Manifest minh họa; kiểm tra merged manifest của app thực. -->
<uses-permission
    android:name="com.android.vending.BILLING" />
```

Dependency Billing có thể merge permission cần thiết; kiểm tra **merged manifest** thay vì tạo cơ chế runtime permission. Billing là dịch vụ kết nối Google Play, **không** gọi Android runtime permission dialog giống Camera/Location.

### 5.2. Tạo BillingClient với listener và pending purchase support

Ví dụ theo nhánh API sử dụng `PendingPurchasesParams`; kiểm tra chữ ký phương thức theo version Billing cụ thể:

```kotlin
// com.example.notes.billing.PlayBillingGateway.kt
package com.example.notes.billing

import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.PurchasesUpdatedListener

class PlayBillingGateway(
    context: Context,
    private val onPurchaseUpdates: PurchasesUpdatedListener
) {
    val client: BillingClient = BillingClient.newBuilder(
        context.applicationContext
    )
        .setListener(onPurchaseUpdates)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build()
        )
        .build()

    fun connect(onReady: () -> Unit, onFailure: (Int) -> Unit) {
        client.startConnection(object : BillingClientStateListener {
            override fun onBillingSetupFinished(result: BillingResult) {
                if (result.responseCode ==
                    BillingClient.BillingResponseCode.OK
                ) {
                    onReady()
                } else {
                    onFailure(result.responseCode)
                }
            }

            override fun onBillingServiceDisconnected() {
                // Ghi trạng thái disconnected và kết nối lại
                // ở thời điểm tiếp theo được phép.
                onFailure(
                    BillingClient.BillingResponseCode
                        .SERVICE_DISCONNECTED
                )
            }
        })
    }

    fun close() = client.endConnection()
}
```

**Không coi đoạn ví dụ là singleton tự quản lý đầy đủ:** production cần tránh hai lần startConnection tranh nhau, trạng thái kết nối, service disconnected/retry có giới hạn, và tránh kết nối sống lâu hơn scope dùng đến. Một số phiên bản Billing mới có cơ chế **automatic service reconnection**; nếu dùng, chọn đúng API cho version đó thay vì tự retry vô hạn. `close()` chỉ gọi khi thực sự kết thúc ownership của gateway, không gọi `endConnection()` giữa lúc đang có một billing flow cần callback.

### 5.3. Kết nối không đồng nghĩa đã mua

`BillingResponseCode.OK` của `startConnection()` chỉ nói **Billing service đã sẵn sàng tại thời điểm đó**. Nó không cho biết:

- Người dùng đã mua gói chưa.
- Sản phẩm `notebook_pro` đang được bán cho account/lãnh thổ này chưa.
- Backend đã xác minh một token hay chưa.
- App có đủ mạng để cập nhật quyền sử dụng không.

Sau kết nối, truy vấn `ProductDetails` để hiển thị catalog và **`queryPurchasesAsync()` để đối soát trạng thái sở hữu**. Không chỉ dựa vào callback xảy ra sau khi user nhấn Mua; app có thể chết trong lúc giao dịch hoàn thành.

### 5.4. Các thời điểm nên query/reconcile

1. Khi BillingClient kết nối thành công trong phiên app phù hợp.
2. Khi Activity/app quay lại foreground sau khi người dùng rời màn Google Play, theo lifecycle hợp lý (tránh query vòng lặp).
3. Sau callback mua thành công hoặc pending có chuyển trạng thái.
4. Khi người dùng chủ động chọn “Khôi phục quyền mua” nếu sản phẩm hỗ trợ.
5. Khi backend thông báo entitlement thay đổi hoặc user chuyển app-account.

Đừng bắt Compose tự gọi query ở **mỗi recomposition**. Repository/ViewModel quản lý side effect, kết quả được đưa vào StateFlow/Room; Compose chỉ hiển thị dữ liệu đã chuẩn hóa.

## 6. Lấy ProductDetails và giá do Google Play trả về

`ProductDetails` mô tả sản phẩm có thể mua, những purchase option/offer tương ứng và giá hiển thị theo môi trường Google Play. **Không tạo một ProductDetails giả** với tên/giá tự đặt để gọi Billing flow. Đối với product ID không thể query, UI nên hiển thị trạng thái “Gói hiện không khả dụng” kèm hành động thử lại hợp lý.

### 6.1. Truy vấn đúng ProductType.INAPP

Ví dụ sử dụng dạng callback `QueryProductDetailsResult` của Billing Library thế hệ mới; nếu bản thư viện dự án có chữ ký khác, điều chỉnh adapter theo API chính thức của version đó:

```kotlin
// com.example.notes.billing.CatalogQueries.kt
package com.example.notes.billing

import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryProductDetailsParams

const val NOTEBOOK_PRO = "notebook_pro"

fun BillingClient.queryNotebookPro(
    onResult: (
        responseCode: Int,
        products: List<com.android.billingclient.api.ProductDetails>
    ) -> Unit
) {
    val product = QueryProductDetailsParams.Product.newBuilder()
        .setProductId(NOTEBOOK_PRO)
        .setProductType(BillingClient.ProductType.INAPP)
        .build()

    val query = QueryProductDetailsParams.newBuilder()
        .setProductList(listOf(product))
        .build()

    queryProductDetailsAsync(query) { result, detailsResult ->
        onResult(
            result.responseCode,
            detailsResult.productDetailsList
        )
        // Với Billing Library mới, kiểm tra thêm
        // detailsResult.unfetchedProductList để phân tích sản phẩm
        // không truy vấn được thay vì coi list rỗng là "user chưa mua".
    }
}
```

**Quan trọng:** `queryProductDetailsAsync` trả catalog, **không** trả trạng thái sở hữu. List rỗng có thể do Console, tài khoản Play, khu vực, thiết bị, kết nối hoặc lỗi transient; không suy “tài khoản chưa mua Pro” chỉ vì catalog rỗng. Trạng thái sở hữu cần `queryPurchasesAsync` và kiểm tra backend.

### 6.2. Chọn purchase option/offer theo sản phẩm thực

Google Play đã hỗ trợ cấu hình các purchase option/offer cho one-time products trong những phiên bản Billing mới. Một ProductDetails có thể có **nhiều lựa chọn giá hợp lệ**, không thể luôn lấy “giá đầu tiên trong danh sách” cho mọi thị trường và gói sản phẩm.

Ví dụ ứng dụng **cố ý chỉ cấu hình một lựa chọn đơn giản** trong bài:

```kotlin
// Ví dụ adapter cho nhánh Billing 8.x cung cấp danh sách
// one-time purchase offers. Đối chiếu API của version đã khóa.
import com.android.billingclient.api.ProductDetails

data class ProOffer(
    val product: ProductDetails,
    val offerToken: String,
    val formattedPrice: String
)

fun oneConfiguredOffer(details: ProductDetails): ProOffer? {
    val offers = details.oneTimePurchaseOfferDetailsList
        ?.filter { it.offerToken.isNotBlank() }
        .orEmpty()

    // Hợp đồng bài học chỉ có một purchase option/offer.
    // Nếu Console có nhiều offer, cần chọn theo eligibility,
    // purchase option và chính sách kinh doanh.
    val offer = offers.singleOrNull() ?: return null
    return ProOffer(
        product = details,
        offerToken = offer.offerToken,
        formattedPrice = offer.formattedPrice
    )
}
```

**Đây là mẫu phụ thuộc version.** Một số bản Billing đời trước biểu diễn one-time purchase dưới dạng `oneTimePurchaseOfferDetails` (một object), trong khi bản mới có nhiều offer/purchase option. Nếu dùng bản cũ, adapter cần lấy giá từ API phù hợp, và cấu hình offer token khi cần; **không paste hai biến thể vào cùng project**. Đọc release notes về one-time products và `launchBillingFlow` của bản Billing dự án dùng.

### 6.3. UI không quyết định tiền tệ

Ví dụ Google Play trả giá đã định dạng (chỉ minh họa): `₫39.000` hoặc `$1.99`. Ứng dụng nên hiển thị trực tiếp `formattedPrice` theo offer đang được bán, không tính từ một trường cứng `price=39000` rồi tự gắn ký hiệu.

| Nguồn dữ liệu | Dùng vào | Không dùng làm gì |
| --- | --- | --- |
| `productId` | Định danh nghiệp vụ ổn định để server xác minh. | Hiển thị như mô tả thân thiện bắt buộc. |
| ProductDetails tên/mô tả | Hiển thị gói mua, giúp user hiểu tính năng. | Chứng minh user đã sở hữu gói. |
| `formattedPrice` | Hiển thị giá/tiền tệ từ Google Play. | Quyết định trạng thái ACTIVE. |
| Offer token / purchase option | Chọn cách mua đã được Play trả về hợp lệ. | Bí mật bảo mật có thể trao quyền mua tùy ý. |
| `purchaseToken` sau giao dịch | Gửi backend xác minh giao dịch. | Mật khẩu server hoặc một cờ “đã trả tiền” tự chứng thực. |

Với một app dùng Jetpack Compose, `ViewModel` nên giữ một UI state như `Loading/Available(ProOffer)/Unavailable`. Một nút Mua chỉ được enabled khi ProductDetails hiện hành hợp lệ và BillingClient sẵn sàng. Nếu dùng discount/subscription khác, UI phải ghi **đầy đủ điều kiện giá/chu kỳ/offer** theo chính sách Play; không áp ví dụ một lần này cho subscription.

## 7. Khởi chạy giao diện mua hàng bằng launchBillingFlow

Phương thức `BillingClient.launchBillingFlow()` cần **Activity hiện hành**, `BillingFlowParams` và thông tin ProductDetails/offer hợp lệ. Không gọi trực tiếp từ WorkManager, Application, Service hoặc trong thân Composable mỗi lần recomposition.

### 7.1. Xây dựng BillingFlowParams

```kotlin
// com.example.notes.billing.LaunchProBilling.kt
package com.example.notes.billing

import android.app.Activity
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.BillingResult

fun launchProPurchase(
    activity: Activity,
    billingClient: BillingClient,
    offer: ProOffer,
    pseudonymousAccountId: String
): BillingResult {
    val product = BillingFlowParams.ProductDetailsParams
        .newBuilder()
        .setProductDetails(offer.product)
        .setOfferToken(offer.offerToken)
        .build()

    val params = BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(listOf(product))
        // Giá trị đã băm/giả danh, KHÔNG dùng email hay PII.
        .setObfuscatedAccountId(pseudonymousAccountId)
        .build()

    return billingClient.launchBillingFlow(activity, params)
}
```

Trong thực tế, `setObfuscatedAccountId()` là thông tin tùy chọn giúp liên kết/an toàn gian lận theo API Play, **không phải một chữ ký chứng minh người dùng app nào đang có quyền**. Tính giá trị giả danh ổn định từ backend hoặc theo cách không lộ email/PII, tuân thủ giới hạn của Billing API; backend vẫn phải dựa vào **session đã xác thực** khi liên kết purchase token.

### 7.2. Đọc BillingResult của lần gọi launch

```kotlin
val launchResult = launchProPurchase(
    activity = activity,
    billingClient = gateway.client,
    offer = currentOffer,
    pseudonymousAccountId = accountHash
)

if (launchResult.responseCode !=
    BillingClient.BillingResponseCode.OK
) {
    // Billing UI có thể chưa được khởi chạy thành công.
    // Hiển thị lỗi/thử lại theo response code.
    // KHÔNG cấp quyền Pro ở đây.
}
```

**Một nhầm lẫn rất phổ biến:** `BillingResponseCode.OK` ở **giá trị trả về của `launchBillingFlow()`** chỉ nói yêu cầu khởi chạy UI được chấp nhận, **không có nghĩa tiền đã được thanh toán**. Kết quả giao dịch được cung cấp qua `PurchasesUpdatedListener` hoặc qua `queryPurchasesAsync()` khi cần khôi phục.

### 7.3. Không mở nhiều billing flow song song

Nếu user bấm mua liên tục, hai billing flow có thể tranh nhau hoặc bị Play từ chối. UI nên:

- Chỉ cho một yêu cầu mua đang chờ trên một màn phù hợp.
- Kiểm tra `BillingClient.isReady` và offer hiện hành trước mỗi lần launch.
- Khóa nút Mua ngay khi bắt đầu xử lý để tránh double tap.
- Khi `launchBillingFlow()` trả lỗi trước khi mở UI, khôi phục nút và hiển thị thông điệp.
- Nếu app chuyển sang background/rotation, không tự launch lại khi Compose render lại.
- Nếu user đổi tài khoản hoặc route, vô hiệu hóa **context UI của yêu cầu cũ**; backend vẫn xử lý giao dịch Google Play hợp lệ theo chính sách, không vứt token một cách mù quáng.

Một yêu cầu mua đang chờ có thể cần correlation ID/`SessionStamp` trong tầng điều phối; ví dụ này **không** giả định kết quả Play chứa đúng mã request UI nội bộ của ứng dụng. Nếu callback tới sau process death, khôi phục purchase bằng Google Play + backend, không chỉ dựa vào biến RAM còn giữ được request cũ.

### 7.4. Khi nào không hiện nút mua?

Không dùng kết quả catalog thay entitlement:

- Nếu backend đã xác nhận `ACTIVE`, hiển thị “Đang sử dụng Pro” thay vì “Mua lại”.
- Nếu có `PURCHASE_PENDING`, hiển thị “Đang chờ hoàn tất thanh toán”; cho xem hướng dẫn, không ép tạo giao dịch trùng.
- Nếu ProductDetails không query được, hiện trạng thái “Chưa tải được thông tin gói”; user vẫn có thể dùng ghi chú miễn phí.
- Nếu app đang offline, không tự đưa ra “giá gần đúng” rồi mở luồng trả tiền không thể thực hiện.
- Nếu Play trả `ITEM_ALREADY_OWNED`, **đối soát purchase** và entitlement; không biến nó thành mã error cho phép tự set Pro=true.

## 8. Xử lý PurchasesUpdatedListener: hủy, đang chờ, đã mua

Listener Billing nhận một `BillingResult` và danh sách `Purchase` (có thể null trong một số nhánh). Nó **không** xác minh server entitlement thay backend. Đặc biệt, `Purchase.PurchaseState.PENDING` là thanh toán chưa hoàn tất, còn `PURCHASED` là tín hiệu đủ để **bắt đầu quy trình xác minh**, không phải bằng chứng client có thể tự mở khóa ngay.

### 8.1. State machine của giao dịch

```text
Catalog AVAILABLE
      │ user bấm Mua
      ▼
Billing UI đang hiển thị
      │
      ├── USER_CANCELED ───► Catalog / NOT_OWNED
      │                      (không logout, không phạt user)
      │
      ├── Billing error ───► RETRYABLE/UNAVAILABLE
      │                      (phân loại theo response)
      │
      └── Callback purchase
              │
              ├── PENDING ─────► PURCHASE_PENDING
              │                  KHÔNG cấp quyền, KHÔNG acknowledge
              │
              └── PURCHASED ───► VERIFYING
                                  │ purchaseToken
                                  ▼
                              Backend + Play API
                                  │
                       ┌──────────┼──────────────┐
                       │          │              │
                     VALID     UNVERIFIED      REVOKED
                       │          │              │
                       ▼          ▼              ▼
                  ENTITLEMENT  WAIT/ERROR      NO ACCESS
                    ACTIVE
                       │
                       ▼
                  ACKNOWLEDGEMENT
                  (chọn client hoặc server)
```

Đây là **một state machine nghiệp vụ**, không phải trạng thái Billing SDK được tạo tự động. Cần thêm xử lý khi Google Play hoàn tất một pending purchase **sau khi user đã rời app** và khi refund/revoke xảy ra sau một purchase trước đó: truy vấn lại purchase khi kết nối, backend polling/RTDN và tái đối soát entitlement.

### 8.2. Phân loại response code trước khi đụng entitlement

| `BillingResponseCode`/tình huống | Ý nghĩa thực hành | Hành động |
| --- | --- | --- |
| `OK` và có purchases | Có thông tin purchase để xử lý. | Xét từng purchase theo state/product; gửi backend nếu PURCHASED. |
| `USER_CANCELED` | Người dùng đóng/hủy giao diện mua. | Trở về gói chưa mua, không log lỗi nghiêm trọng, không tự mở lại dialog. |
| `ITEM_ALREADY_OWNED` | Play đang nhận diện sở hữu product. | Query purchases và backend, không mở khóa chỉ từ response code. |
| `SERVICE_DISCONNECTED`/service unavailable | Kết nối Billing không sẵn sàng. | Reconnect có giới hạn/backoff; giữ trạng thái cũ có giải thích. |
| `ITEM_UNAVAILABLE` | Product/offer không mua được ở tình huống này. | Re-query ProductDetails, kiểm tra Console/account/offer. |
| `DEVELOPER_ERROR` | Sai cách gọi API hoặc cấu hình. | Ghi chẩn đoán không nhạy cảm; sửa code/config, không retry liên tục. |
| `NETWORK_ERROR` hoặc lỗi tạm theo version | Không có kết quả mua chắc chắn. | Hiển thị thử lại/đối soát, không suy giao dịch thất bại vĩnh viễn. |
| Các mã không nhận diện | SDK/platform có thể bổ sung mã. | Fail closed, giữ quyền cũ có kiểm chứng; thu thập mã để chẩn đoán. |

**Không coi callback hủy là lệnh hoàn tiền.** User nhấn Back trước khi hoàn tất một flow chưa chắc có bất cứ giao dịch nào; một refund cần trạng thái từ Google Play/backend, không phải cờ UI do người dùng bấm.

### 8.3. Chuẩn hóa Purchase thành sự kiện gửi backend

```kotlin
// com.example.notes.billing.PurchaseEvents.kt
package com.example.notes.billing

import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

sealed interface PurchaseEvent {
    data object Cancelled : PurchaseEvent
    data class Pending(val productId: String) : PurchaseEvent
    data class ReadyForVerification(
        val productId: String,
        val purchaseToken: String,
        val acknowledgedOnPlay: Boolean
    ) : PurchaseEvent
    data class Error(val responseCode: Int) : PurchaseEvent
}

fun notebookPurchaseListener(
    emit: (PurchaseEvent) -> Unit
): PurchasesUpdatedListener = PurchasesUpdatedListener { result, purchases ->

    when (result.responseCode) {
        BillingClient.BillingResponseCode.USER_CANCELED -> {
            emit(PurchaseEvent.Cancelled)
        }
        BillingClient.BillingResponseCode.OK -> {
            purchases.orEmpty().forEach { purchase ->
                if (!purchase.products.contains(NOTEBOOK_PRO)) {
                    return@forEach
                }
                when (purchase.purchaseState) {
                    Purchase.PurchaseState.PENDING -> {
                        emit(PurchaseEvent.Pending(NOTEBOOK_PRO))
                    }
                    Purchase.PurchaseState.PURCHASED -> {
                        emit(
                            PurchaseEvent.ReadyForVerification(
                                productId = NOTEBOOK_PRO,
                                purchaseToken = purchase.purchaseToken,
                                acknowledgedOnPlay =
                                    purchase.isAcknowledged
                            )
                        )
                    }
                    else -> Unit // Chưa có trạng thái đủ điều kiện.
                }
            }
        }
        else -> emit(PurchaseEvent.Error(result.responseCode))
    }
}
```

**Đặc điểm an toàn:** đoạn callback **không đặt `isPro=true`**, không gọi `acknowledgePurchase()` trong nhánh PENDING, không log raw purchaseToken và không giả định `purchase.orderId` luôn tồn tại (pending purchase có thể không có order ID). Một purchase có thể chứa nhiều sản phẩm tùy API/loại flow; backend phải kiểm tra **chính xác product ID/package/quantity** theo hợp đồng.

Trong code production, tránh truyền raw purchaseToken qua các tầng analytics/log hoặc lưu plaintext tràn lan; hãy chuyển token qua đường truyền TLS tới endpoint backend với phiên ứng dụng đã xác thực, dùng queue có scope đúng và trạng thái xử lý idempotent. Client có thể phải giữ token đủ lâu để retry nếu backend offline, nhưng lưu trữ và vòng đời token phải được thiết kế, không đơn thuần đưa vào DataStore bình thường như một cờ sở hữu.

### 8.4. PENDING không được mở khóa

Một giao dịch pending có thể cần người dùng hoàn tất một bước thanh toán khác. Nguyên tắc:

- Khi `purchaseState == PENDING`, UI hiển thị “Đang chờ thanh toán” và cho user tiếp tục dùng tính năng miễn phí.
- **Không cấp entitlement** mới cho `notebook_pro`.
- **Không acknowledge** một giao dịch chưa ở trạng thái PURCHASED.
- Không tự retry mua lại mỗi lần user mở app; dùng query purchases để kiểm tra trạng thái mới.
- Khi chuyển thành PURCHASED, thực hiện xác minh/ACK như lần mua bình thường, kể cả nếu callback lần đầu đã mất.
- Nếu giao dịch pending bị hủy/không hoàn tất, cập nhật UI theo trạng thái Google Play/backend; không coi `PENDING` là quyền được đảm bảo.

Việc cho user tiếp tục trải nghiệm gói miễn phí khi pending là hợp lý; không nên khóa cả ứng dụng chỉ vì gói Pro chưa được thanh toán xong.

### 8.5. Callback có thể tới nhiều lần hoặc không tới

Sau khi user bấm thanh toán, app có thể:

- Bị kill trước `onPurchasesUpdated`.
- Bị đưa xuống nền trong lúc Play giao tiếp ngân hàng.
- Mất mạng sau khi Play đã chấp nhận nhưng trước khi backend xử lý.
- Nhận cùng purchaseToken qua listener và qua `queryPurchasesAsync`.

Do đó **mọi handler phải idempotent**. Gửi lại purchaseToken vào backend nên là thao tác có thể lặp an toàn; backend lưu unique token key và chỉ cấp quyền một lần. Truy vấn purchases sau khi app kết nối lại giúp bắt giao dịch chưa được callback đầy đủ, nhưng không thay realtime backend events cho refund hoặc giao dịch thay đổi ngoài phiên app.

## 9. Backend xác minh purchaseToken và quyết định entitlement

Google Play Billing SDK **không phải** một kho dữ liệu phân quyền an toàn ở client. Khi mua một product có giá trị kinh tế, backend phải kiểm tra token với **Google Play Developer API**, rồi cấp entitlement ở **phía máy chủ**. Google Play service account/credential chỉ đặt trên backend, tuyệt đối không gói trong Android app.

### 9.1. Contract API giữa app và backend

Ví dụ request khi app nhận trạng thái PURCHASED:

```http
POST /v1/billing/google-play/verify
Authorization: Bearer <app-session-token>
Content-Type: application/json

{
  "packageName": "com.example.notes",
  "productId": "notebook_pro",
  "purchaseToken": "<opaque-play-purchase-token>",
  "clientRequestId": "verify-req-101"
}
```

Các token trong ví dụ là **placeholder học thuật**, không phải token thật. `Authorization` được backend kiểm tra để xác định tài khoản đang gọi; `packageName/productId` là dữ kiện cần đối chiếu, **không phải lựa chọn tùy ý client được phép áp quyền**.

Một response thành công chỉ phát sau khi backend đã xác minh và commit quyền sử dụng:

```json
{
  "accountId": "acct-A",
  "productId": "notebook_pro",
  "entitlement": "ACTIVE",
  "entitlementVersion": 12,
  "verifiedBy": "GOOGLE_PLAY",
  "acknowledgement": "PENDING_OR_CONFIRMED"
}
```

**Không đặt purchaseToken trong response nếu UI không cần.** Backend có thể ack ngay sau durable grant hoặc để worker xử lý ack riêng; ở mục 10 bài chọn kiến trúc server acknowledge để dễ phục hồi. App chỉ cần biết entitlement và version, không cần cầm credential gọi Google Play API.

### 9.2. Những điều backend cần kiểm tra

Tối thiểu:

1. **Phiên app:** token app hợp lệ, biết tài khoản thật sự là `acct-A`. Không tin `accountId` ở request body.
2. **Package và sản phẩm:** purchase thực sự thuộc `com.example.notes` và product `notebook_pro`, đúng type/số lượng theo contract.
3. **Purchase state từ Google Play:** giao dịch đã hoàn tất (*purchased*), không còn pending, bị hủy hoặc đã bị vô hiệu.
4. **Token uniqueness:** một token không được dùng để mở khóa tùy ý nhiều account/entitlement khác nhau.
5. **Ownership policy:** token đang gắn với đúng account app theo quy tắc backend; handle trường hợp restore và đổi thiết bị theo cơ chế đã xác định.
6. **Fraud/void/refund:** kiểm tra revocation/voided purchases và cập nhật quyền theo dữ liệu server/realtime notifications khi có.
7. **Version và idempotency:** nếu client gửi lại cùng token, backend trả cùng kết quả bền, không cấp trùng.
8. **ACK state:** ghi rõ đã acknowledge hay còn công việc cần xử lý; không đánh dấu hoàn tất toàn quy trình chỉ vì entitlement active.

**API Google Play cần chọn theo phiên bản hiện hành của Developer API.** Với one-time products, Google có API purchase products thế hệ mới (ví dụ nhánh `purchases.productsv2`) và các API legacy tùy sản phẩm/tích hợp. Không hard-code tên endpoint đời cũ vào code mobile; adapter backend sử dụng API được Google hỗ trợ theo loại product đang bán, kiểm tra trường trạng thái thật, không chỉ kiểm chữ “OK” trong HTTP.

### 9.3. Một quy trình verify idempotent ở backend

```text
App POST verify(token, requestedProduct)
             │ app session đã xác thực
             ▼
Backend lookup purchaseToken
             │
             ├── Token đã liên kết acct-A
             │     → trả trạng thái hiện tại cho acct-A
             │
             ├── Token liên kết acct-B
             │     → từ chối gắn cho acct-A tùy policy
             │
             └── Token chưa biết
                      │
                      ▼
                Google Play API verify
                      │
                      ├── PENDING / INVALID / VOIDED
                      │      → không cấp quyền
                      │
                      └── PURCHASED + khớp app/product
                             │
                             ▼
                    DB transaction backend:
                       unique purchaseToken
                       binding accountId
                       entitlement ACTIVE
                       acknowledgementJob PENDING
                             │
                             ▼
                         Trả entitlement
```

Ở backend có thể dùng một bảng/ledger:

| Trường | Ví dụ | Vì sao cần? |
| --- | --- | --- |
| `purchaseTokenHash/tokenRef` | Mã token được bảo vệ lưu server | Lookup idempotent, không phát token ra logs. |
| `accountId` | acct-A | Gắn quyền mua với tài khoản app. |
| `productId` | notebook_pro | Chỉ mở đúng gói. |
| `purchaseState` | PURCHASED | Phân biệt với pending và revoked. |
| `entitlementState` | ACTIVE | Nguồn chân lý của quyền. |
| `entitlementVersion` | 12 | Giúp app bỏ qua cache/response cũ. |
| `ackState` | PENDING / ACKED | Theo dõi acknowledge. |
| `lastVerifiedAt` | Thời điểm backend đối soát | TTL/revocation policy, không phải bằng chứng vĩnh viễn. |

**Ràng buộc database:** phải có unique constraint cho purchase token theo hệ thống định danh tương ứng, xử lý race nhiều requests. Một transaction backend phải không thể cấp entitlement cho cả A và B khi hai request verify cùng token đến đồng thời. Product ID cùng nhau vẫn phải kiểm tra quantity và eligibility nếu sau này app thêm sản phẩm khác.

### 9.4. Không tin hoàn toàn vào giá trị từ app

Một request bị giả mạo có thể gửi `productId="notebook_pro"` và một chuỗi token tùy ý. Backend **không** cấp quyền vì request trông đúng JSON. Nó cần gọi Play API theo credential server, xử lý response state, và kiểm tra purchase thực sự thuộc app/sản phẩm, chưa bị sử dụng trái policy. Nếu mạng tới Google Play API lỗi, trả trạng thái “đang xác minh”/retry phù hợp; **không** cấp quyền mới như cách “fail open” để UX bớt chờ.

## 10. Acknowledge giao dịch: cấp quyền và xác nhận không phải một thao tác

Với gói **non-consumable** `notebook_pro`, khi Google Play đã ghi nhận mua hàng ở trạng thái **PURCHASED**, hệ thống của ứng dụng cần:

1. Xác minh tính hợp lệ của giao dịch.
2. **Cấp entitlement bền** theo account/app policy.
3. **Acknowledge purchase** với Google Play **nếu chưa được acknowledge**.

Google Play có thời hạn acknowledgement cho các giao dịch được yêu cầu acknowledge; tài liệu Billing thông thường nêu **3 ngày** đối với purchase đã hoàn tất, nếu không có thể bị tự động hoàn tiền và thu hồi. Trong môi trường license testing, một số thời hạn test được **rút ngắn** để có thể thử tình huống không ACK; không thiết kế hệ thống dựa vào chính xác cùng thời gian test như production. Bắt đầu tính theo giao dịch chuyển thành **PURCHASED**, không acknowledge trong lúc còn PENDING.

### 10.1. Chọn **một** nơi chịu trách nhiệm acknowledge

Hai phương án hợp lệ về kiến trúc:

| Phương án | Ai gọi API acknowledge? | Ưu/nhược điểm |
| --- | --- | --- |
| **Backend acknowledge** (phương án chính của bài) | Sau khi verify + commit entitlement, backend dùng Google Play Developer API theo purchase/token phù hợp. | Chịu được app offline/process death; cần cấu hình service account/API quyền tối thiểu và retry server. |
| **Client acknowledge** | Sau khi backend phản hồi đã verify/cấp entitlement, client gọi `BillingClient.acknowledgePurchase()`. | Đơn giản cho demo nhỏ; phải có retry nếu client chết/mất Play connection và quan sát kết quả. |

**Không để cả client và backend đồng thời ack “cho chắc”** một cách tùy tiện. Chọn một **owner chính**, theo dõi `acknowledgementState` và xử lý idempotent. Nếu đổi kiến trúc giữa hai phương án, phải thiết kế migration/tương thích trước khi deploy, không ghi hai nơi với logic đối lập.

### 10.2. Luồng backend acknowledge được chọn

```text
Purchase.PURCHASED trên Android
            │
            ▼
Backend verify purchaseToken với Google Play
            │
            ▼
Transaction backend:
  token linked to acct-A
  entitlement=ACTIVE
  acknowledgementJob=PENDING
            │ COMMIT
            ▼
Background job backend gọi acknowledge API
            │
            ├── success / already acknowledged
            │      → ackState=ACKED
            │
            ├── transient failure
            │      → retry có backoff, có cảnh báo deadline
            │
            └── state invalid/refunded
                   → đối soát Play, cập nhật entitlement
```

**Thứ tự:** phải bảo đảm cấp quyền đã được ghi bền trước khi công nhận xử lý xong giao dịch. Nếu backend acknowledge thành công nhưng chưa commit entitlement, user có thể đã trả tiền mà ứng dụng không mở tính năng. Vì vậy dùng DB transaction/outbox công việc ACK và cơ chế recovery, không gộp mù lệnh HTTP ngoài database transaction thành một bước “atomic” tưởng tượng.

Backend job nên:

- Gọi đúng API acknowledge cho **one-time in-app purchase** mà product/version sử dụng.
- Kiểm tra trạng thái đã acknowledge để không xử lý lại vô hạn.
- Retry lỗi tạm với giới hạn và alert trước thời hạn.
- Không retry liên tục lỗi không thể phục hồi (token invalid, permission server thiếu) mà không có xử lý phù hợp.
- Theo dõi các giao dịch **PURCHASED nhưng chưa ACK** với dashboard/alert; một worker cron “có lẽ sẽ chạy” không phải bảo đảm.
- Tái xác minh nếu Google Play trả revoked/voided và đồng bộ lại entitlement.

### 10.3. Nếu chọn client acknowledge thì code sẽ khác

Đoạn sau **chỉ để minh họa phương án thay thế**, không được chạy nếu backend đã là owner acknowledge:

```kotlin
// Chỉ dành cho kiến trúc CLIENT ACKNOWLEDGE sau khi backend
// ĐÃ xác minh và commit entitlement. KHÔNG gọi cho PENDING.
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient

fun acknowledgeAfterVerified(
    billingClient: BillingClient,
    purchaseToken: String,
    alreadyAcknowledged: Boolean,
    onFinished: (Boolean) -> Unit
) {
    if (alreadyAcknowledged) {
        onFinished(true)
        return
    }
    val params = AcknowledgePurchaseParams.newBuilder()
        .setPurchaseToken(purchaseToken)
        .build()
    billingClient.acknowledgePurchase(params) { result ->
        onFinished(
            result.responseCode ==
                BillingClient.BillingResponseCode.OK
        )
    }
}
```

**Đừng gắn callback `acknowledgePurchase()` với “đã cấp Pro” nếu chưa có backend verified entitlement.** Nếu ACK lỗi sau khi backend đã cấp quyền, UI không nên xóa entitlement ngay lập tức mà phải trình bày trạng thái được backend trả và tổ chức retry/đối soát; nếu hết thời hạn và Play tự thu hồi, backend phải cập nhật REVOKED.

### 10.4. Không consume một non-consumable

`consumeAsync()` làm thay đổi trạng thái sở hữu theo ngữ nghĩa consumable. Vì `notebook_pro` là mở khóa tính năng lâu dài:

- Chỉ **acknowledge** sau xử lý thành công.
- Không “consume để test mua lại”.
- Không mua lại cùng product trên cùng Play account khi đã sở hữu; `ITEM_ALREADY_OWNED` phải dẫn tới truy vấn/khôi phục chứ không tự tiêu hao.
- Khi Play Console xử lý refund/void test purchase, entitlement cần cập nhật theo backend, không tự tạo purchase token từ phía client để thay.

## 11. Khôi phục quyền mua và nguồn chân lý qua Room + ViewModel

Kết nối Google Play và nhấn Mua là những sự kiện hiếm. Một người dùng có thể mở app hàng trăm lần mà không vào màn thanh toán; Compose vẫn phải biết gói Pro đang hoạt động hay không. Hãy tách **kho entitlement backend**, **cache Room** và **UI state**.

### 11.1. Room lưu cache entitlement có version

```kotlin
// com.example.notes.billing.data.EntitlementEntity.kt
package com.example.notes.billing.data

import androidx.room.Entity

@Entity(
    tableName = "entitlements",
    primaryKeys = ["accountId", "productId"]
)
data class EntitlementEntity(
    val accountId: String,
    val productId: String,
    // NOT_OWNED / ACTIVE / REVOKED / VERIFYING
    val state: String,
    val serverVersion: Long,
    val serverCheckedAtMs: Long
)
```

```kotlin
// com.example.notes.billing.data.EntitlementDao.kt
package com.example.notes.billing.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface EntitlementDao {
    @Query("""
        SELECT * FROM entitlements
        WHERE accountId = :accountId AND productId = :productId
        LIMIT 1
    """)
    fun observe(
        accountId: String,
        productId: String
    ): Flow<EntitlementEntity?>

    @Query("""
        SELECT * FROM entitlements
        WHERE accountId = :accountId AND productId = :productId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        productId: String
    ): EntitlementEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(entitlement: EntitlementEntity)
}
```

**Quan trọng về tính đơn điệu:** `upsert()` ví dụ chưa xử lý response server tới **sai thứ tự**. Production cần transaction/conditional update chỉ nhận phiên bản `serverVersion` mới hơn hoặc bằng theo policy, tránh response ACTIVE v11 đến muộn ghi đè REVOKED v12. Không để client tăng `serverVersion` tùy ý.

### 11.2. Đọc trạng thái từ backend, không suy từ ProductDetails

Một endpoint:

```http
GET /v1/entitlements/notebook_pro
Authorization: Bearer <app-session-token>
```

Response minh họa:

```json
{
  "accountId": "acct-A",
  "productId": "notebook_pro",
  "state": "ACTIVE",
  "version": 12,
  "checkedAt": "2026-12-15T08:00:00Z"
}
```

Giá trị thời điểm **chỉ minh họa**, không khẳng định backend thật có schema này. Client đồng bộ vào Room qua repository, chỉ chấp nhận dữ liệu thuộc account hiện đang được phép và version hợp lệ. Khi logout A/login B, ViewModel quan sát **scope B**, không tái sử dụng một singleton `isPro` của A.

### 11.3. Một chính sách offline rõ ràng

Không có một “đáp án duy nhất” cho việc dùng gói Pro khi mất mạng. Chính sách phụ thuộc giá trị tính năng, yêu cầu chống gian lận, privacy và cách khôi phục purchase. Có thể chọn:

| Tình huống | Chính sách ví dụ |
| --- | --- |
| Backend vừa xác minh ACTIVE và app offline ngắn. | Cho mở tính năng cục bộ trong một **TTL cache có giới hạn**, nếu sản phẩm chấp nhận. |
| User chưa từng xác minh purchase, app đang offline. | Không cấp ACTIVE mới chỉ vì người dùng khẳng định đã mua. |
| Cache ACTIVE đã hết TTL hoặc có dấu hiệu logout/đổi account. | Yêu cầu xác minh lại hoặc giới hạn tác vụ Pro theo policy; không mở nhầm account. |
| Có cache REVOKED mới hơn ACTIVE. | Dừng Pro; không để response cũ hồi sinh quyền. |
| Dùng tính năng Pro để upload cloud lớn. | Server luôn kiểm tra entitlement ở API request, không dựa vào cache trên điện thoại. |

**Bảo mật:** một file Room trên thiết bị có thể bị sửa ở môi trường bị xâm phạm. Vì vậy một cache `ACTIVE` không được backend tin để miễn phí dịch vụ có phí. Với tính năng **chỉ chạy hoàn toàn cục bộ**, ứng dụng chấp nhận một mức hạn chế offline rõ ràng; không hứa chống gian lận tuyệt đối bằng SQLite.

### 11.4. Reconcile khi app có quyền chạy lại

Khi Billing kết nối:

1. Query current purchases cho `INAPP`, tránh chỉ tin vào listener của flow mua mới.
2. Với purchase `PURCHASED` chưa được backend xử lý, gửi purchaseToken đến endpoint verify theo session đúng.
3. Với purchase `PENDING`, cập nhật trạng thái chờ, không mở khóa.
4. Gọi endpoint entitlement backend để biết **quyền hiện hành**, bao gồm refund/revoke.
5. Upsert cache Room theo account/version; Compose cập nhật từ Flow.
6. Nếu user đổi account trong lúc query/verify, bỏ qua **UI effect cũ** và xử lý token theo chính sách liên kết account của backend, không tự gắn cho account mới.

Không xóa entitlement chỉ vì một lần `queryPurchasesAsync()` trả lỗi mạng hoặc Billing service chưa sẵn sàng. **Không tìm thấy purchase** cần được đối chiếu backend/policy, bởi trạng thái client có thể chưa đồng bộ hoặc quyền đã được xử lý qua backend. Nguồn quyết định quyền vẫn là server.

## 12. Kotlin/Compose: màn mua gói và luồng trạng thái không giả lập thanh toán

Màn Compose nên **hiển thị trạng thái**, không giữ trực tiếp `BillingClient` trong một Composable. Tổ chức trách nhiệm:

```text
BillingClient trong adapter Android
      │ ProductDetails + PurchaseEvents
      ▼
BillingRepository / BillingCoordinator
      ├── Google Play: catalog + purchase listener/query
      ├── API backend: verify token + current entitlement
      └── Room: cached entitlement for current account
                 │
                 ▼
ViewModel: combine/flatMapLatest theo session
                 │ StateFlow
                 ▼
Compose: trạng thái, giá Play, nút "Mua"
                 │ onClick
                 ▼
Activity/host: launchBillingFlow(offer thực)
```

### 12.1. Tách trạng thái hiển thị khỏi sự kiện bên ngoài

```kotlin
// com.example.notes.billing.ui.ProScreenModels.kt
package com.example.notes.billing.ui

data class ProCatalogOffer(
    val productId: String,
    val formattedPrice: String
)

sealed interface ProPurchaseStatus {
    data object NotOwned : ProPurchaseStatus
    data object WaitingForPayment : ProPurchaseStatus
    data object Verifying : ProPurchaseStatus
    data object Active : ProPurchaseStatus
    data object Revoked : ProPurchaseStatus
    data class Error(val message: String) : ProPurchaseStatus
}

data class ProScreenState(
    val accountId: String? = null,
    val offer: ProCatalogOffer? = null,
    val purchaseStatus: ProPurchaseStatus =
        ProPurchaseStatus.NotOwned,
    val billingConnected: Boolean = false,
    val launchingFlow: Boolean = false
)
```

`ProCatalogOffer` là **DTO chỉ để hiển thị**. Muốn launch, adapter Billing phải giữ ProductDetails/offer token **tương ứng và còn hợp lệ**; tuyệt đối không tái tạo ProductDetails từ DTO hoặc price. Nếu reload catalog/offer thay đổi, adapter phải cập nhật lựa chọn và UI state.

### 12.2. Composable nhận callback được điều phối từ host

```kotlin
// com.example.notes.billing.ui.NotebookProScreen.kt
package com.example.notes.billing.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotebookProScreen(
    state: ProScreenState,
    onBuyClicked: () -> Unit,
    onRestoreClicked: () -> Unit
) {
    val canBuy = state.accountId != null &&
        state.billingConnected &&
        state.offer != null &&
        state.purchaseStatus is ProPurchaseStatus.NotOwned &&
        !state.launchingFlow

    Column(
        modifier = Modifier.padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Sổ tay Pro")
        Text("Mở xuất PDF nhiều trang và mẫu ghi chú nâng cao.")

        when (val status = state.purchaseStatus) {
            ProPurchaseStatus.NotOwned -> {
                val price = state.offer?.formattedPrice
                Text(
                    if (price == null) "Đang tải giá từ Google Play"
                    else "Giá trên Google Play: " + price
                )
            }
            ProPurchaseStatus.WaitingForPayment ->
                Text("Giao dịch đang chờ hoàn tất thanh toán.")
            ProPurchaseStatus.Verifying -> {
                CircularProgressIndicator()
                Text("Đang xác minh giao dịch với máy chủ.")
            }
            ProPurchaseStatus.Active ->
                Text("Sổ tay Pro đang hoạt động.")
            ProPurchaseStatus.Revoked ->
                Text("Quyền Pro đã bị thu hồi. Hãy kiểm tra tài khoản.")
            is ProPurchaseStatus.Error -> Text(status.message)
        }

        Button(enabled = canBuy, onClick = onBuyClicked) {
            Text("Mua gói Pro")
        }
        Button(onClick = onRestoreClicked) {
            Text("Kiểm tra và khôi phục quyền mua")
        }
    }
}
```

Màn hình này **không trực tiếp gọi `launchBillingFlow()`**: callback gửi intent người dùng tới ViewModel/coordinator; **host Activity** đang foreground chọn đúng `ProOffer` trong BillingRepository rồi gọi API. Nó cũng không bật Pro chỉ vì một callback nhấn nút. Việc hủy thanh toán phải đưa trạng thái phù hợp về UI mà không tự gọi lại onBuyClicked.

### 12.3. ViewModel theo đúng tài khoản đang đăng nhập

Có thể định nghĩa các hợp đồng để test mà không cần Google Play:

```kotlin
// com.example.notes.billing.ui.ProScreenPorts.kt
package com.example.notes.billing.ui

import kotlinx.coroutines.flow.Flow

data class AppSession(
    val accountId: String,
    val generation: Long
)

interface AppSessionSource {
    val session: Flow<AppSession?>
}

interface EntitlementSource {
    // Dữ liệu đã được backend xác minh và cache đúng account.
    fun observePro(accountId: String): Flow<ProPurchaseStatus>
    suspend fun refreshFromBackend(accountId: String)
}

interface BillingCatalogSource {
    val offer: Flow<ProCatalogOffer?>
    val connected: Flow<Boolean>
    suspend fun refreshCatalog()
    suspend fun reconcilePlayPurchases()
}
```

```kotlin
// com.example.notes.billing.ui.ProScreenViewModel.kt
package com.example.notes.billing.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class ProScreenViewModel(
    sessions: AppSessionSource,
    private val entitlements: EntitlementSource,
    private val catalog: BillingCatalogSource
) : ViewModel() {
    private val sessionFlow = sessions.session
    private val launchingFlow = MutableStateFlow(false)

    private val scopedStatus = sessionFlow.flatMapLatest { session ->
        if (session == null) {
            flowOf(ProPurchaseStatus.NotOwned)
        } else {
            entitlements.observePro(session.accountId)
        }
    }

    val state: StateFlow<ProScreenState> =
        combine(
            sessionFlow,
            scopedStatus,
            catalog.offer,
            catalog.connected,
            launchingFlow
        ) { session, entitlement, offer, connected, launching ->
            ProScreenState(
                accountId = session?.accountId,
                offer = offer,
                purchaseStatus = entitlement,
                billingConnected = connected,
                launchingFlow = launching
            )
        }.stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            ProScreenState()
        )

    fun onBillingFlowLaunchStarted() {
        launchingFlow.value = true
    }

    fun onBillingFlowLaunchFinished() {
        launchingFlow.value = false
    }

    fun refresh() {
        viewModelScope.launch {
            catalog.refreshCatalog()
            catalog.reconcilePlayPurchases()
            val accountId = state.value.accountId ?: return@launch
            entitlements.refreshFromBackend(accountId)
        }
    }
}
```

**Lưu ý quan trọng:** `flatMapLatest` scope UI theo account, nhưng code trên chưa đủ để chống mọi kết quả bất đồng bộ đến muộn; `refresh()` lấy account từ state có thể đã đổi. Trong sản phẩm thật cần giữ `AppSession(accountId,generation)` **ở thời điểm bắt đầu request** và đối chiếu khi response đến, đồng thời repository/backend chỉ upsert đúng account nguồn. Nếu user logout A/login B trong lúc refresh/verify, response A không được ghi vào trạng thái B.

Ngoài ra, `launchingFlow` không tự reset nếu process bị kill hoặc callback không đến; trạng thái mới tạo ở RAM khởi tạo false và lúc app foreground lại phải **query purchases**. Không lưu `launchingFlow=true` vĩnh viễn trong Room. Compose không được dùng `ProScreenState.Active` từ RAM cũ như bằng chứng quyền truy cập cho API server.

### 12.4. Host Android điều phối việc launch

```kotlin
// Pseudocode bên trong host FragmentActivity/ComponentActivity
// khi user nhấn nút Mua; các instance đi từ DI/Repository.
//
// val current = sessionProvider.current() ?: return
// val offer = billingRepository.currentProOffer()
//     ?: return showUnavailableMessage()
// if (!billingClient.isReady) return retryConnection()
// if (!billingRepository.tryAcquirePurchaseFlowLock()) return
//
// viewModel.onBillingFlowLaunchStarted()
// val billingResult = launchProPurchase(
//     activity = this,
//     billingClient = billingClient,
//     offer = offer,
//     pseudonymousAccountId = current.pseudonymousPlayAccountId
// )
// if (billingResult.responseCode != BillingResponseCode.OK) {
//     billingRepository.releasePurchaseFlowLock()
//     viewModel.onBillingFlowLaunchFinished()
//     showErrorForResponse(billingResult.responseCode)
// }
//
// PurchasesUpdatedListener/queryPurchasesAsync sẽ điều phối các
// bước PENDING/PURCHASED và backend verification sau này.
```

Đây là **pseudocode ghép**, không phải một Activity chạy độc lập; `sessionProvider`, `billingRepository`, UI effect, nguồn `ProductDetails` và callback để reset lock phải được implement. Khi user đóng Play UI, bản UI mới phải lấy sự thật từ purchase/backend, không giữ spinner vĩnh viễn. Một timeout UI có thể cho phép thử lại **truy vấn trạng thái**, không tự mua lần thứ hai.

### 12.5. Không phát quyền Pro toàn cục chỉ bằng một StateFlow

Nếu user A đã ACTIVE và user B đăng nhập ngay sau đó, một biến:

```kotlin
// SAI:
// val isPro = MutableStateFlow(true)
// if (isPro.value) allowAllAccountsToUsePro()

// ĐÚNG hướng thiết kế:
// val entitlement = repository.observeEntitlement(
//     authenticatedAccountId,
//     productId = "notebook_pro"
// )
// Server vẫn xác minh quyền trong các API tính phí.
```

Một cờ cache có thể dùng để hiển thị nhanh trong **đúng tài khoản và TTL** nhưng không thể là nguồn chân lý cho backend. Nếu tính năng Pro cho phép thêm file lớn, backend của API upload phải kiểm tra entitlement server của account đang gửi, không tin `isPro=true` từ điện thoại.

## 13. Mất mạng, WorkManager, hoàn tiền và liên kết nhiều tài khoản

Với mua hàng, ứng dụng có hai loại công việc nền:

- **Điện thoại:** khôi phục purchase chưa gửi backend, lấy entitlement mới sau reconnect, cập nhật Room; có thể dùng WorkManager khi cần chạy bền.
- **Máy chủ:** xác minh token bằng Google Play, acknowledge giao dịch và theo dõi các thay đổi trạng thái từ Play; có job/realtime notification riêng.

WorkManager **không thay** backend worker hoặc Google Play Developer API, và không nên cố mở giao diện thanh toán từ background. Ngoài ra, WorkManager không có quyền chạy trái trạng thái **Force stop** khi người dùng buộc dừng app; backend job ACK cần hoạt động độc lập với việc Activity có tồn tại hay không.

### 13.1. Không phụ thuộc hoàn toàn vào callback mua hàng

Một tình huống thực tế:

```text
T0  User acct-A nhấn Mua notebook_pro
T1  Play UI xác nhận giao dịch PURCHASED
T2  Android process bị kill trước khi PurchasesUpdatedListener
T3  Backend chưa nhận purchaseToken từ app
T4  User mở lại ứng dụng
T5  BillingClient kết nối → queryPurchasesAsync(INAPP)
T6  App lấy lại PURCHASED token, gửi backend verify
T7  Backend xác minh → entitlement ACTIVE + enqueue server ACK
T8  Room cập nhật ACTIVE cho acct-A
```

Nếu user không mở lại app sớm, những luồng thông báo server-side phù hợp của Google Play (ví dụ **Real-time Developer Notifications**, RTDN) có thể giúp backend phát hiện trạng thái thay đổi, nhưng RTDN **không chứa đủ mọi dữ kiện để tự cấp quyền không kiểm chứng**: backend vẫn cần tra cứu/đối soát trạng thái thực với Developer API và chính sách account linking. Đặc biệt, backend cần biết purchase gắn với app account nào; thông báo Play không tự quyết định `acct-A` hay `acct-B` trong dữ liệu ứng dụng.

### 13.2. Query Purchases sau kết nối

```kotlin
// com.example.notes.billing.RestoreQueries.kt
package com.example.notes.billing

import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.QueryPurchasesParams

fun BillingClient.queryOwnedOneTimeProducts(
    onResult: (Int, List<Purchase>) -> Unit
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(BillingClient.ProductType.INAPP)
        .build()

    queryPurchasesAsync(params) { result, purchases ->
        onResult(result.responseCode, purchases)
    }
}
```

Sau callback:

1. Kiểm tra `responseCode == OK` trước khi sử dụng purchase list.
2. Lọc sản phẩm `purchase.products.contains("notebook_pro")` và trạng thái.
3. `PENDING` → hiển thị đang chờ, không cấp Pro.
4. `PURCHASED` → gửi backend verify cùng token, tránh gửi trùng vô hạn.
5. Lấy entitlement hiện hành từ backend, upsert Room đúng account.
6. Ghi nhận các giao dịch không còn xuất hiện và refund/revocation theo dữ liệu backend; **không** tự thu hồi quyền chỉ dựa vào một response query lỗi.

Khi app cài trên thiết bị mới dùng đúng Google Play account, `queryPurchasesAsync()` có thể giúp phát hiện sản phẩm đang sở hữu, nhưng **không tự giải quyết chính sách liên kết quyền với tài khoản app khác**.

### 13.3. Cần lưu gì để retry trên máy?

Một phương án là dùng **outbox nghiệp vụ** với ID nhỏ và token được bảo vệ phù hợp:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `verificationId` | `verify-101` | ID operation cục bộ, idempotent. |
| `accountId` | `acct-A` | Không gửi cho server bằng phiên B. |
| `productId` | `notebook_pro` | Quyền cần xác minh. |
| `purchaseTokenRef` | Key tham chiếu vùng token được bảo vệ | Không nhét raw token vào WorkManager Data/log. |
| `status` | `QUEUED` / `RETRY` / `WAITING_AUTH` / `DONE` | Phân loại nguyên nhân chờ. |
| `attemptCount/nextRetryAt` | Dữ kiện retry có giới hạn | Không spam Play/backend liên tục. |

**Không bắt buộc phải lưu raw purchaseToken lâu trên máy** nếu có thể query lại Purchase từ Google Play khi kết nối. Nếu yêu cầu xử lý offline queue và lưu token, cân nhắc keystore/encryption, giới hạn retention, kiểm soát backup/log và tuyệt đối không tự viết token vào analytics. Token có thể cần đi tới backend để verify nhưng đó không phải license key có thể phát tán công khai.

### 13.4. Worker chỉ đồng bộ lại, không tự mua hàng

```kotlin
// com.example.notes.billing.sync.BillingReconcileScheduler.kt
package com.example.notes.billing.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class BillingReconcileScheduler(context: Context) {
    private val manager = WorkManager.getInstance(
        context.applicationContext
    )

    fun schedule(accountId: String) {
        val request =
            OneTimeWorkRequestBuilder<BillingReconcileWorker>()
                .setInputData(workDataOf("accountId" to accountId))
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS
                )
                .build()

        manager.enqueueUniqueWork(
            "billing-reconcile-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

```kotlin
// com.example.notes.billing.sync.BillingReconcileWorker.kt
package com.example.notes.billing.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

sealed interface ReconcileResult {
    data object Complete : ReconcileResult
    data object RetryLater : ReconcileResult
    data object WaitingForAccountLogin : ReconcileResult
}

interface BillingReconcileUseCase {
    suspend fun refreshEntitlementAndPendingPurchases(
        accountId: String
    ): ReconcileResult
}

class BillingReconcileWorker(
    context: Context,
    params: WorkerParameters,
    private val useCase: BillingReconcileUseCase
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val account = inputData.getString("accountId")
            ?: return Result.failure()
        return try {
            when (
                useCase.refreshEntitlementAndPendingPurchases(account)
            ) {
                ReconcileResult.Complete -> Result.success()
                ReconcileResult.RetryLater -> Result.retry()
                ReconcileResult.WaitingForAccountLogin ->
                    // Domain outbox giữ WAITING_AUTH, không retry
                    // theo chu kỳ vô tận khi thiếu đúng session.
                    Result.success()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

Mẫu `BillingReconcileWorker` có dependency constructor bổ sung `BillingReconcileUseCase`: để chạy thật, cần cấu hình **WorkerFactory/Hilt** thích hợp. `refreshEntitlementAndPendingPurchases()` là use case cần triển khai; nó phải quyết định có được gọi Billing service trong điều kiện nền hiện hành hay nên đợi foreground, và không nhận input từ nguồn không đáng tin. **WorkManager chỉ schedule**, không thực hiện xác minh mua hàng hay mở Billing UI tự động.

**Khi WAITING_AUTH:** worker không gửi purchase của A bằng bearer token B; lưu trạng thái chờ trong domain store và khi user A đăng nhập lại, app có thể schedule reconciliation mới. Trả `Result.success()` ở đây chỉ kết thúc **lượt kiểm tra**, không đồng nghĩa giao dịch đã được cấp quyền.

### 13.5. RTDN, refund và revoked purchases

Một gói non-consumable có thể bị **refund/voided** sau khi từng có trạng thái PURCHASED/ACTIVE. Backend cần cơ chế xử lý:

```text
Play status change / RTDN
          │
          ▼
Backend queue (dedupe notification ID)
          │
          ▼
Google Play Developer API verify current status
          │
          ├── PURCHASED + hợp lệ
          │     → ACTIVE/ACK reconciliation
          │
          └── VOIDED / REVOKED / invalid
                → entitlement REVOKED (version +1)
                → API server chặn tính năng Pro
                → Mobile đồng bộ Room và khóa UI Pro
```

RTDN là một **tín hiệu cần đối soát**, không nên coi message Pub/Sub bất kỳ là lệnh cấp quyền trực tiếp. Backend phải xác thực nguồn, chống replay/deduplicate, đối chiếu state với Play API và xử lý sự kiện không theo thứ tự. Voided Purchases API hoặc API liên quan giúp phát hiện giao dịch bị hoàn tiền/thu hồi theo contract thực; không đoán refund chỉ từ việc app nhận `USER_CANCELED` ở UI.

**Thời gian thu hồi:** có thể có độ trễ từ lúc Play hoàn tiền tới lúc backend nhận/đối soát và app cache cập nhật. Một ứng dụng muốn bảo vệ chi phí server cần **kiểm tra entitlement ở server request**, không dựa vào việc điện thoại đã nhận thông báo revocation.

### 13.6. Khôi phục khi thay thiết bị hoặc đổi tài khoản app

Giả sử người dùng có Play purchase token hợp lệ và tài khoản Google Play hiện tại vẫn sở hữu `notebook_pro`:

| Tình huống | Hành vi đúng theo chính sách bài |
| --- | --- |
| Cùng `acct-A`, cài lại app trên thiết bị mới. | Query purchase từ Play, gửi token backend; backend nhận ra liên kết cũ A và trả ACTIVE. |
| Trên cùng thiết bị user logout A rồi login B. | UI B không tự hưởng entitlement A từ cache; backend từ chối tái liên kết token sang B nếu policy không cho. |
| User đang ở B nhấn “Khôi phục quyền mua” cho token đã gắn A. | Hiển thị hướng dẫn dùng đúng tài khoản/liên hệ hỗ trợ phù hợp; không tự chuyển ownership chỉ vì cùng Play account. |
| User xóa dữ liệu app. | Room cache biến mất; Google Play/backend vẫn có lịch sử hợp lệ, app xây lại state sau đăng nhập/query. |
| Product đã refund. | Không khôi phục ACTIVE từ token cũ khi backend thấy revoked/voided. |
| Không có mạng. | Không tự tạo entitlement mới; dùng cache ACTIVE còn hợp lệ trong TTL nếu chính sách cho phép. |

Nếu sản phẩm thực muốn cho **chuyển entitlement** từ A sang B, đó là luồng chuyển quyền được xác minh với kiểm soát gian lận/quyền tài khoản, không tự ngầm thực hiện trong callback Play. Các trường hợp gia đình, nhiều thiết bị hoặc nhiều account cần hợp đồng nghiệp vụ rõ riêng.

### 13.7. Bảo vệ purchaseToken và bí mật backend

- **Không** nhúng Google Play service-account credential/JSON/private key trong APK/Room.
- **Không** ghi purchaseToken thô vào logcat, Crashlytics, analytics, query string URL hoặc Intent public.
- **Không** gửi token sang một backend không xác thực/TLS hoặc một tài khoản không phù hợp.
- **Không** tin các string `productId`/`purchaseToken` do UI hoặc deep link tự cung cấp là bằng chứng thanh toán.
- **Không** đặt entitlement cấp phí bằng một SharedPreferences boolean không có ràng buộc server.
- Phân quyền Google Play API cho service account theo nguyên tắc tối thiểu và xoay vòng credential khi cần.
- Nếu lưu token hoặc operation locally để retry, bảo vệ vòng đời và dọn theo policy; token là dữ liệu có giá trị để xác minh giao dịch.

Những nguyên tắc này cũng áp dụng cho môi trường thử: test token và account có thể không rút tiền thật nhưng vẫn có thể khiến backend cấp quyền sai nếu pipeline thiếu xác minh.

## 14. Kiểm thử Play Billing: từ fake domain đến giao dịch test thật

Một bài test Billing có **ba lớp**:

1. **Unit test** quy tắc trạng thái: hủy không mở Pro, pending không mở Pro, callback trùng không cấp trùng.
2. **Backend integration test** với purchase token test/contract Google Play và database entitlement: verified purchase, token uniqueness, ACK retry, refund/revoke, account mapping.
3. **End-to-end trên Google Play testing environment**: bản app đúng package/build, tester đủ quyền, ProductDetails/offer thật, UI thanh toán test và trạng thái Google Play thật.

Không lấy fake purchase object trong unit test làm bằng chứng Google Play đã xử lý thanh toán thật. Ngược lại, một screenshot Google Play hiện giá cũng **không chứng minh** backend đã xác minh hoặc ACK token.

### 14.1. Ma trận kiểm thử theo điều kiện độc lập

| ID | Điều kiện/hành động | Kết quả đúng |
| --- | --- | --- |
| B01 | Mở màn Pro trước khi Billing kết nối. | Loading/unavailable; không tự đặt ACTIVE. |
| B02 | Query đúng `notebook_pro` INAPP ở account/license tester hợp lệ. | Có ProductDetails/offer/giá Play trả về; không hard-code. |
| B03 | Product chưa active hoặc tester chưa đủ quyền. | Không tìm thấy/chưa mua được; UI có thông báo, không fake ProductDetails. |
| B04 | Play trả nhiều one-time offers/purchase options. | App chọn offer theo policy/eligibility, không chọn mù offer đầu. |
| B05 | User bấm Mua một lần. | Gọi BillingFlow ở Activity foreground, không từ Worker/Compose recomposition. |
| B06 | User bấm Mua hai lần rất nhanh. | Không mở hai flow song song; state/lock reset hợp lý. |
| B07 | User bấm Back/Hủy trong Play UI. | Không mất note, không logout, không cấp Pro. |
| B08 | Test instrument trả declined. | Không cấp entitlement mới, UI giữ gói miễn phí. |
| B09 | Test instrument trả pending. | Giao dịch PENDING; không cấp Pro, không ACK. |
| B10 | Pending chuyển thành purchased hợp lệ. | Backend verify + cấp entitlement, rồi ACK, chỉ khi đã purchased. |
| B11 | Purchase success nhưng backend mất mạng. | VERIFYING/WAITING_NETWORK; không tự set Pro từ token chưa verify. |
| B12 | Backend verify token sản phẩm khác. | Từ chối; không gắn quyền notebook_pro. |
| B13 | Backend verify token package khác. | Từ chối; không gắn entitlement app. |
| B14 | Callback listener trùng với queryPurchases. | Backend idempotent, token chỉ liên kết một lần. |
| B15 | App bị kill sau Google Play PURCHASED trước callback. | Khi mở lại queryPurchases tìm purchase và verify; không mất quyền. |
| B16 | Backend đã commit entitlement, ACK job chưa chạy. | Vẫn theo dõi/đẩy ACK trong deadline; không cấp entitlement lần hai. |
| B17 | ACK bị lỗi tạm; backend job retry. | Retry có backoff và alert; không consume product. |
| B18 | Google Play trả ITEM_ALREADY_OWNED. | Query purchases/entitlement; không tự tạo purchase mới hay tự cấp Pro. |
| B19 | App cài lại/có thiết bị mới, cùng acct-A. | Khôi phục theo purchase token + backend mapping A. |
| B20 | A mua, logout A rồi login B. | B không tự có Pro theo token/cache của A. |
| B21 | Một token A được gửi verify dưới session B. | Backend tuân policy account linking, chặn cấp trái phép. |
| B22 | Server response ACTIVE v11 tới sau REVOKED v12. | Cache Room không hồi sinh ACTIVE cũ. |
| B23 | Test refund/void purchase qua công cụ Play. | Backend đối soát và thu hồi entitlement, UI cập nhật. |
| B24 | App offline khi ACTIVE cache vẫn trong TTL. | Hành vi theo policy offline rõ; backend không tin client cache. |
| B25 | App offline, user chưa bao giờ mua/xác minh. | Không cấp ACTIVE mới. |
| B26 | License tester không đúng, Play UI báo tiền thật. | **Dừng test**, không xác nhận mua thật; sửa cấu hình tester. |
| B27 | User chọn khôi phục khi Play service disconnected. | Có retry/reconnect phù hợp, không crash/reset dữ liệu. |
| B28 | WorkManager đã chạy xong nhưng backend còn WAITING_AUTH. | Không báo mọi giao dịch đã xử lý; trạng thái quyền đọc từ backend. |
| B29 | API Google Play Developer không có permission hoặc key bị lỗi. | Backend verify thất bại có quan sát/alert; không fail-open. |
| B30 | Người dùng hủy Play UI sau khi giao dịch khác đã ACTIVE từ trước. | Không xóa entitlement ACTIVE hợp lệ chỉ vì hủy flow mua mới. |

**Để test đúng B15/B23**, cần kiểm tra hai nguồn: Play purchase state **và** database entitlement backend sau khi xác minh. Thêm Room local view giúp chứng minh UI đọc đúng source, nhưng không thay backend evidence.

### 14.2. Unit test reducer thuần Kotlin

Tách quyết định nghiệp vụ ra một hàm thuần, dễ test không cần Play Store:

```kotlin
// com.example.notes.billing.domain.PurchaseDecision.kt
package com.example.notes.billing.domain

enum class ObservedPlayState {
    PENDING, PURCHASED, UNKNOWN
}

sealed interface PurchaseDecision {
    data object ShowPending : PurchaseDecision
    data object SendToBackendForVerification : PurchaseDecision
    data object DoNotGrant : PurchaseDecision
}

fun decidePurchase(
    observed: ObservedPlayState
): PurchaseDecision = when (observed) {
    ObservedPlayState.PENDING -> PurchaseDecision.ShowPending
    ObservedPlayState.PURCHASED ->
        PurchaseDecision.SendToBackendForVerification
    ObservedPlayState.UNKNOWN -> PurchaseDecision.DoNotGrant
}
```

```kotlin
// src/test/.../PurchaseDecisionTest.kt
package com.example.notes.billing.domain

import org.junit.Assert.assertEquals
import org.junit.Test

class PurchaseDecisionTest {
    @Test
    fun pendingMustNotUnlockPro() {
        assertEquals(
            PurchaseDecision.ShowPending,
            decidePurchase(ObservedPlayState.PENDING)
        )
    }

    @Test
    fun purchasedMustStillGoToBackend() {
        assertEquals(
            PurchaseDecision.SendToBackendForVerification,
            decidePurchase(ObservedPlayState.PURCHASED)
        )
    }

    @Test
    fun unknownStateIsNotAValidPurchase() {
        assertEquals(
            PurchaseDecision.DoNotGrant,
            decidePurchase(ObservedPlayState.UNKNOWN)
        )
    }
}
```

**Lưu ý:** reducer không có quyền trực tiếp cấp `ACTIVE`. Tất cả nhánh chỉ ra hành động tiếp theo; entitlement được trả về từ backend. Một unit test tương tự có thể kiểm tra `USER_CANCELED` không khiến logout hoặc clear note, và `ITEM_ALREADY_OWNED` dẫn tới reconciliation thay vì client “tự cấp Pro”.

### 14.3. Backend cần test idempotency và concurrency

Nếu có thể lập trình integration test cho backend, đặt tình huống:

```text
Request 1: session acct-A, token T, notebook_pro
Request 2: session acct-A, token T, notebook_pro  (đồng thời)
Request 3: session acct-B, token T, notebook_pro  (đến muộn)

Backend Google Play verify trả PURCHASED/valid cho T.

Expected:
  - T chỉ được liên kết acct-A một lần.
  - Có đúng một entitlement ACTIVE cho acct-A theo policy.
  - Request 2 nhận kết quả idempotent, không ghi quyền trùng.
  - Request 3 bị từ chối liên kết T sang B.
  - ACK job chỉ có một owner; retry an toàn nếu mạng lỗi.
```

Đừng test chỉ bằng một request tuần tự và tuyên bố “không thể cấp trùng” khi database chưa có unique key/transaction phù hợp. Kiểm thử concurrency cần phát request đồng thời và kiểm tra trạng thái database cuối.

Thêm ca:

- T vốn PENDING nhưng client tự gửi `productId=notebook_pro`; backend phải giữ pending, không ACTIVE.
- Token bị refund/voided nhưng app gửi lại sau khi đã cache ACTIVE; backend trả REVOKED theo version mới.
- Purchase token T của package khác; backend không được cấp quyền.
- Google Play API timeout; backend giữ verification state retry, không ghi ACTIVE giả.
- Backend commit entitlement xong nhưng ACK request timeout; job retry/đối soát ACK, không consume.

### 14.4. Kịch bản end-to-end trong Google Play license testing

**Chuẩn bị môi trường**

1. Đưa build test lên internal testing track với application ID đúng.
2. Kiểm tra người thử đã vào track và đúng Google account ở Play Store.
3. Thêm đúng account vào License testing, xác nhận UI giao dịch test trước khi bấm thanh toán.
4. Đảm bảo `notebook_pro` và offer/purchase option đã cấu hình, available với môi trường hiện tại.
5. Dùng backend/staging có log **không chứa raw purchaseToken** và dashboard entitlement/ACK.
6. Dùng hai app-account `acct-A` và `acct-B`; ghi lại case ID, Android API, Billing Library version và product state trên Console.

**Quy trình kiểm thử PURCHASED**

1. Đăng nhập app-account A, mở màn Pro; kiểm tra giá từ ProductDetails.
2. Bấm Mua một lần; xác nhận UI Play **test purchase**.
3. Chọn test instrument phê duyệt thanh toán.
4. Quan sát listener/query trả `PURCHASED`.
5. Quan sát backend verify token/product/package và commit entitlement ACTIVE cho A.
6. Quan sát backend ACK job từ PENDING tới ACKED.
7. UI Compose bật tính năng Pro từ backend/Room A, **không** vì listener tự set boolean.
8. Kill/relaunch app; query purchases + backend vẫn trả cùng ACTIVE và không tạo entitlement duplicate.
9. Logout A/login B; B không thấy Pro của A theo policy.

**Quy trình kiểm thử PENDING và CANCEL**

- Với test instrument pending/slow phù hợp, quan sát `PENDING` và xác nhận **không** unlock/ACK. Khi mô phỏng hoàn tất, quan sát server verification rồi mới cấp quyền.
- Với test instrument declined hoặc user bấm Back, xác nhận không có entitlement mới, không xóa ghi chú, không tự mở lại dialog.
- Một số test instrument hoặc trạng thái pending **không hỗ trợ trên mọi account/thiết bị**; nếu không tạo được điều kiện test, ghi INCONCLUSIVE và bổ sung backend/domain test, không bịa bằng chứng Google Play đã phát pending.

### 14.5. Bằng chứng cần giữ

| Nguồn | Dữ liệu nên ghi | Dữ liệu không nên log |
| --- | --- | --- |
| App UI | Trạng thái gói, mã test case, ProductDetails có/không, price được hiển thị. | Purchase token thô, email Google, nội dung ghi chú riêng. |
| Billing adapter | Response code, purchase state, productId, correlation ID ẩn danh. | Credentials, order ID nhạy cảm không cần thiết. |
| Backend verify | Token reference đã bảo vệ, account binding, trạng thái verify, entitlement version. | Service account JSON, access token và raw purchase token trong log phổ thông. |
| Backend ACK job | Job ID, ackState, số lần retry, outcome. | Bí mật Google Play API. |
| Room | Cache state/version của **đúng account**. | Bằng chứng xác minh purchase duy nhất. |
| WorkManager | Work ID/state, constraints, retry. | Bằng chứng thay server ACK. |

**PASS** khi chứng minh được Play test purchase hợp lệ → backend verified → entitlement ACTIVE đúng account → ACK, và PENDING/CANCEL không cấp quyền. **FAIL** nếu client tự cấp quyền từ price/token chưa verify, duplicate token mở nhiều account hoặc pending được ACK. **INCONCLUSIVE** nếu chỉ thấy màn trả tiền nhưng không có dữ liệu backend/ACK, hoặc tester không thực sự thuộc môi trường license testing.

### 14.6. Bảng chẩn đoán lỗi thường gặp

| Vấn đề | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `ProductDetails` rỗng. | Sai productId/type, Console chưa active, tester/region/build sai. | Kiểm tra ProductDetails result và unfetched reason; đối chiếu Console. |
| Play Store báo không thể mua sản phẩm. | App chưa đủ điều kiện, product không có offer hợp lệ. | Dùng bản Play testing, kiểm tra ProductDetails và install source. |
| Chỉ hiện phương thức trả tiền thật. | Không đúng license tester hoặc Play account đang chọn. | **Dừng test**, xác minh account test. |
| `launchBillingFlow` trả OK mà Pro không mở. | OK chỉ là launch; chưa có PURCHASED/verify. | Theo dõi listener/query/backend. |
| User hủy nhưng UI vẫn spinner. | Flow lock không reset ở USER_CANCELED/process death. | Xử lý cancellation và re-query khi resume. |
| Purchase PENDING nhưng Pro mở. | Client set `isPro=true` quá sớm. | Không cấp quyền trước backend verified PURCHASED. |
| Người dùng đã trả tiền nhưng chưa mở Pro. | Callback mất, backend verify lỗi hoặc chưa reconcile. | Query purchases, retry backend verification, hiển thị chờ. |
| Play tự hoàn tiền sau mua test. | Purchase không được acknowledge đúng thời hạn. | Kiểm tra ACK owner, job retry/deadline và logs server. |
| Sau logout A, B cũng có Pro. | Entitlement local không scope account hoặc token bị relink sai. | Dùng composite key account/product, backend token ownership. |
| Refund nhưng UI còn ACTIVE. | Chưa nhận RTDN/reverify hoặc cache offline quá lâu. | Server revoke, version tăng, refresh Room và xét TTL. |
| WorkManager retry vô tận trên 401. | Không phân biệt lỗi cần đăng nhập lại. | Đặt WAITING_AUTH, chỉ chạy lại khi đúng session. |
| SKU details code không build với Billing mới. | Trộn `SkuDetails`/ProductDetails hoặc API signature khác version. | Chốt version, sửa adapter theo migration guide, không tự đoán. |

## 15. Bài thực hành: thử gói Sổ tay Pro với Google Play Billing

**Đề bài.** Bạn đang xây dựng một ứng dụng Android Kotlin/Compose có Room lưu ghi chú, ViewModel/StateFlow hiển thị gói tính năng và WorkManager đồng bộ khi có mạng. Nhóm muốn thử tính năng **Sổ tay Pro** qua Play Billing mà **không thu tiền thật trong bài kiểm thử**.

Sản phẩm trong Google Play Console:

| Trường | Giá trị |
| --- | --- |
| App package | `com.example.notes` |
| Product ID | `notebook_pro` |
| Product type | `INAPP` — mua một lần, **non-consumable** |
| Quyền được mở | Xuất PDF nhiều trang, sử dụng mẫu ghi chú nâng cao |
| User app ban đầu | `acct-A` |
| User app thứ hai | `acct-B` |
| Google account test | License tester được thêm vào internal testing track |
| Backend policy | Purchase token chỉ liên kết **một** app-account; verify với Play Developer API |
| ACK owner | **Backend** sau khi verify và commit entitlement |
| Entitlement trước bài | `NOT_OWNED` |
| Test price | Giá được trả bởi `ProductDetails` trên thiết bị, **không cố định** |

**Quy ước:** các ca A–G dưới đây là **độc lập**. Bắt đầu lại trạng thái ban đầu cho mỗi ca, **trừ các bước nằm trong cùng ca** được mô tả là nối tiếp. Mã token `token-T1`, `token-T2` và version là **giả định để luyện suy luận**, không phải token thật có thể gọi Google Play.

### 15.1. Ca A — Người dùng hủy giao dịch thử

Tài khoản app A đang nhìn thấy giá Pro từ Google Play. Người dùng bấm **Mua**, Play UI xuất hiện, sau đó bấm **Back/Hủy**. Callback cho biết `USER_CANCELED`.

**Câu hỏi:**

1. Giá trên màn nên lấy từ đâu? Có được hard-code `₫39.000` vì tester ở Việt Nam không?
2. `launchBillingFlow()` trả `BillingResponseCode.OK` ngay lúc mở UI có nghĩa đã mua không?
3. Khi `USER_CANCELED`, có được gọi backend cấp entitlement ACTIVE hoặc xóa ghi chú cũ không?
4. Có nên tự mở lại billing flow ngay trong callback hủy không?
5. Giao diện nên hiện hành động gì sau khi user hủy?

### 15.2. Ca B — Thanh toán đang PENDING

Độc lập với A, user chọn test instrument trả `PurchaseState.PENDING` cho `notebook_pro` và token `token-T1`. Chưa có tín hiệu Play chuyển sang PURCHASED.

**Câu hỏi:**

1. App có được bật tính năng xuất PDF Pro khi đang PENDING không?
2. Backend có nên commit entitlement ACTIVE không?
3. Có được acknowledge token ở thời điểm này không?
4. UI nên hiển thị nội dung gì để người dùng hiểu tình trạng?
5. Khi user quay lại app sau một lúc, dùng API nào để lấy lại trạng thái purchase thay vì tự mua thêm?

### 15.3. Ca C — PURCHASED, backend verify và ACK

Độc lập với A/B, Play trả `PURCHASED` của `notebook_pro` với token `token-T1`. Backend verify với Google Play thấy:

```text
packageName = com.example.notes
productId   = notebook_pro
purchaseState = PURCHASED
purchaseToken = token-T1
linkedAccount = none (chưa có liên kết)
app session khi verify = acct-A
entitlementVersion hiện tại = 4
```

Backend thực hiện kiểm tra và transaction thành công, gắn `token-T1` cho `acct-A` và tạo entitlement version 5 ACTIVE, nhưng ACK job chưa chạy.

**Câu hỏi:**

1. Ai là nguồn quyết định trạng thái purchase, ai quyết định entitlement và ai quản lý cache?
2. Sau transaction backend, `acct-A` nhận quyền gì? Version entitlement nào?
3. Vì ACK job chưa chạy, có được coi toàn bộ vòng đời purchase đã hoàn tất không?
4. Backend phải gọi API nào về mặt chức năng cho non-consumable: acknowledge hay consume?
5. Nếu ACK request timeout, cần đối soát/retry như thế nào?
6. Vì sao không để backend vừa ACK vừa consume gói Pro?

### 15.4. Ca D — App bị kill sau khi Play mua nhưng trước callback

Độc lập với các ca trên: Play đã chuyển `token-T2` thành PURCHASED, nhưng Android kill process trước khi `PurchasesUpdatedListener` kịp xử lý. Room chưa có ACTIVE, backend chưa nhận token.

**Câu hỏi:**

1. Khi user mở lại app, có được kết luận chưa mua vì listener không ghi log success không?
2. Billing API nào giúp truy vấn current INAPP purchases?
3. Sau khi có lại token, app phải làm gì trước khi mở Pro?
4. Nếu backend nhận cùng token qua nhiều request từ queryPurchases/retry, làm sao tránh cấp quyền hai lần?
5. Nếu server chưa trả kết quả vì mất mạng, UI nên hiển thị trạng thái nào?

### 15.5. Ca E — Đổi tài khoản sau khi đã mua

Độc lập với A–D: token `token-T1` đã được backend gắn với `acct-A` và entitlement ACTIVE v5. Người dùng logout A, login `acct-B` trên **cùng thiết bị Google Play** và bấm “Khôi phục quyền mua”.

**Câu hỏi:**

1. `queryPurchasesAsync()` có thể trả token mà Play account đang sở hữu; kết quả đó có tự cấp Pro cho B không?
2. Backend phải kiểm tra điều kiện liên kết token nào?
3. Room/Compose cần thay đổi scope ra sao khi chuyển từ A sang B?
4. Có được dùng một cờ global `isPro=true` từ màn A để hiển thị Pro cho B không?
5. Nếu sản phẩm muốn hỗ trợ chuyển quyền từ A sang B, cần thiết kế luồng nào?

### 15.6. Ca F — Refund sau khi từng ACTIVE

Độc lập với A–E: `acct-A` đang có entitlement ACTIVE version 8. Google Play hoàn tiền/void giao dịch test theo công cụ hợp lệ. Backend nhận tín hiệu và reverify, sau đó ghi `REVOKED` version 9. Vì mạng chậm, một response cũ `ACTIVE version 8` đến thiết bị **sau** response REVOKED v9.

**Câu hỏi:**

1. Nếu Room upsert mù mọi response theo thứ tự đến, có rủi ro gì?
2. Cache cần xử lý `serverVersion` như thế nào?
3. API server cho tính năng Pro nên quyết định ra sao sau khi revocation có hiệu lực?
4. Có được dùng `USER_CANCELED` từ UI mua làm bằng chứng refund không?
5. Nếu thiết bị offline chưa nhận REVOKED, chính sách cache cần giải quyết rủi ro gì?

### 15.7. Ca G — Thử nghiệm sai tài khoản License testing

Độc lập với A–F: bản app đã được phát qua internal testing track, nhưng người kiểm thử vô tình đăng nhập **một Google account không nằm trong license testing**. Màn Play yêu cầu phương thức thanh toán thật.

**Câu hỏi:**

1. Có được nhấn xác nhận để “xem thử có trừ tiền không” không?
2. Vì sao có quyền cài bản internal test chưa bảo đảm đây là giao dịch không mất tiền?
3. Hai cấu hình tester cần kiểm tra ở đâu?
4. Mã package/product ID/offer cần đối chiếu với những gì?
5. Trong báo cáo kiểm thử, nên đánh trạng thái PASS, FAIL hay INCONCLUSIVE nếu không thể tạo test purchase đúng điều kiện?

### 15.8. Gợi ý tự đối chiếu

| Ca | Kết luận đúng |
| --- | --- |
| A — Giá | Giá lấy từ `ProductDetails`/offer hiện hành, không hard-code tiền tệ. |
| A — BillingResult OK | Chỉ là yêu cầu mở Play UI thành công, chưa phải thanh toán thành công. |
| A — User hủy | Không cấp Pro, không xóa note/phiên, không tự hiện lại prompt; cho thử lại khi user chọn. |
| B — PENDING | Chưa có quyền Pro; không cấp entitlement mới, **không acknowledge**. |
| B — Khi quay lại | Query `INAPP` purchases/entitlement, không tự mua lần nữa. |
| C — Phân tầng | Google Play xác minh purchase; backend cấp entitlement ACTIVE v5 cho acct-A; Room cache để UI. |
| C — ACK | Owner backend phải acknowledge sau durable grant; không consume non-consumable; retry/alert ACK. |
| D — Callback mất | `queryPurchasesAsync()` khôi phục token PURCHASED, backend verify rồi mới cấp ACTIVE. |
| D — Retry | Backend unique token, idempotency và account binding; không cấp trùng. |
| D — Backend offline | Giữ VERIFYING/WAITING_NETWORK, không mở quyền mới từ token chưa xác minh. |
| E — Đổi account | Token Play account không tự mở Pro cho B; backend check liên kết A, Room scope theo account. |
| E — Chuyển quyền | Cần luồng có xác minh/chính sách rõ, không tự chuyển từ callback UI. |
| F — Refund | REVOKED v9 thắng ACTIVE v8; cache không được hồi sinh quyền cũ. |
| F — API server | Chặn tính năng Pro theo entitlement server sau revocation. |
| F — Offline cache | TTL/refresh policy rõ; không tin ACTIVE mãi mãi. |
| G — Tài khoản test sai | **Dừng** trước thanh toán thật; kiểm tra track tester và license tester riêng. |
| G — Đánh giá | Không tuyên bố PASS mua thử nếu không tạo được test purchase/đủ bằng chứng; ghi INCONCLUSIVE và blocker cấu hình. |

### 15.9. Checklist trước khi cho sản phẩm ra mắt thật

1. **Product modeling:** `notebook_pro` là one-time non-consumable, không dùng consume; subscription/consumable có kiến trúc riêng.
2. **Play Console:** package/release/test account đúng, product active và offer available theo lãnh thổ.
3. **Thanh toán thử:** dùng account license tester, xác minh test purchase trước khi xác nhận, không dùng thẻ tiền thật cho bài test.
4. **Billing Library version:** chốt bản thư viện còn được Google Play hỗ trợ, đối chiếu `ProductDetails`/offer APIs và manifest.
5. **BillingClient:** quản lý kết nối, disconnect/reconnect, timeout, retry/backoff; không duplicate listener/flow.
6. **Catalog:** giá/điều kiện gói từ Google Play, không tự làm lại giá hoặc fake ProductDetails.
7. **Billing flow:** chỉ mở từ foreground Activity do người dùng bấm, chặn double tap, không tự launch qua recomposition.
8. **Purchase states:** PENDING không cấp quyền/ACK, PURCHASED chuyển sang backend verify, USER_CANCELED là hành động bình thường.
9. **Backend verification:** session app, product/package/state/token/quantity, anti-replay, transaction/unique token/account ownership.
10. **Entitlement:** backend là nguồn chân lý, Room chỉ cache per account/product/version và có offline TTL/revocation policy.
11. **Acknowledge:** chọn owner rõ, bảo đảm sau durable grant, retry/alert trước thời hạn và xử lý refunded/voided.
12. **Khôi phục:** `queryPurchasesAsync()` khi kết nối/foreground hợp lý, xử lý callback mất hoặc pending chuyển PURCHASED.
13. **RTDN:** backend xác thực thông báo, đối soát Play Developer API, bảo vệ thứ tự event và refund.
14. **WorkManager:** chỉ reconcile/retry công việc hợp lệ khi được phép; không tự mua hàng, không chứa purchaseToken thô trong InputData.
15. **Tài khoản:** không gắn token của A sang B vì cùng thiết bị Google Play; restore/transfer cần backend policy.
16. **Bảo mật:** không đưa Google Play service account key vào APK, không ghi raw token/PII vào log/analytics.
17. **Kiểm thử ba tầng:** fake reducer, backend idempotency/concurrency, và end-to-end license tester trên Play.
18. **Bằng chứng trung thực:** UI hiện “Pro” chưa đủ nếu chưa kiểm tra backend verified/ACK; không kết luận từ một screenshot hoặc WorkInfo SUCCEEDED.

### 15.10. Tài liệu nền tảng để cập nhật theo phiên bản

- [Google Play Billing — Overview](https://developer.android.com/google/play/billing): mô hình giao dịch và tích hợp thư viện.
- [Google Play Billing — Integrate](https://developer.android.com/google/play/billing/integrate): BillingClient, ProductDetails, BillingFlowParams, query purchases.
- [Google Play Billing — Test](https://developer.android.com/google/play/billing/test): license testing, test purchases và kiểm tra phản hồi.
- [Google Play Billing — Lifecycle](https://developer.android.com/google/play/billing/lifecycle): xử lý pending, verify, acknowledge và state transition.
- [Google Play Developer API](https://developers.google.com/android-publisher): xác minh/acknowledge server và quản lý trạng thái purchase.
- [Real-time Developer Notifications](https://developer.android.com/google/play/billing/rtdn-reference): tín hiệu trạng thái mua hàng, cần reverify server.
- [Google Play Billing — Migration / Release notes](https://developer.android.com/google/play/billing/release-notes): kiểm tra Billing Library version, ProductDetails và offer API.

**Kết luận:** để thêm gói tính năng sổ tay qua **Play Billing trong môi trường thử**, cần nhiều hơn một nút Mua: cấu hình đúng sản phẩm và license tester trong Play Console, lấy ProductDetails/giá từ Google Play, mở Billing UI từ Activity foreground, xử lý **hủy/PENDING/PURCHASED** đúng bản chất, xác minh purchaseToken ở backend trước khi cấp entitlement, **acknowledge** giao dịch đã xử lý và khôi phục trạng thái bằng query/reconciliation khi app bị gián đoạn. Room, ViewModel và Compose chỉ phản ánh entitlement được xác minh cho **đúng tài khoản**; WorkManager chỉ hỗ trợ đồng bộ/retry có điều kiện. Một bài test chỉ hoàn thành khi chứng minh được đường đi từ **Google Play test purchase → backend verification → quyền Pro → acknowledgement**, không mở khóa sai tài khoản, không cấp quyền cho giao dịch pending và không vô tình thu tiền thật của người kiểm thử.
