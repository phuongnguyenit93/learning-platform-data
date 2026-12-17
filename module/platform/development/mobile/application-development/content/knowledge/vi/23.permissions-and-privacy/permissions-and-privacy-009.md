# Quản lý định danh quảng cáo hoặc theo dõi khi ứng dụng có nhu cầu

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt **định danh quảng cáo**, **định danh cài đặt ứng dụng**, **định danh tài khoản**, **phép đo quảng cáo** và **theo dõi liên ứng dụng/liên website**.
2. Giải thích tại sao một SDK quảng cáo được thêm vào dự án không đương nhiên được thu thập IDFA/Advertising ID hoặc kết hợp dữ liệu nhiều công ty.
3. Nhận diện khi nào iOS/iPadOS cần **App Tracking Transparency (ATT)**, cách sử dụng `NSUserTrackingUsageDescription`, `ATTrackingManager` và các trạng thái authorization.
4. Phân biệt **Android Google Play services Advertising ID (AAID/GAID)** với `AD_ID` normal permission, lựa chọn xóa/reset ID của người dùng và yêu cầu consent theo mục đích.
5. Không sử dụng `ANDROID_ID`, IDFV, Firebase installation ID, App Set ID, email hash hoặc fingerprint như đường vòng nhằm vượt lựa chọn từ chối theo dõi.
6. Thiết kế **privacy gate** phân biệt OS authorization, lựa chọn người dùng theo mục đích, điều kiện pháp lý/chính sách, khả năng SDK và tính sẵn có của identifier.
7. Xây dựng luồng **chỉ khởi tạo SDK/cấp dữ liệu cho SDK khi được phép**, dừng thu thập khi bị thu hồi và xử lý event đang chờ.
8. Chọn phương án đo lường ít xâm phạm hơn, như **AdAttributionKit**, các báo cáo tổng hợp và quảng cáo theo ngữ cảnh khi phù hợp.
9. Đánh giá **SDK bên thứ ba, privacy manifest, Google Play Data safety, Apple App Privacy** và trách nhiệm công bố việc thu thập/chia sẻ dữ liệu.
10. Viết ví dụ Kotlin/Android và Swift/iOS có kiểm tra trạng thái, không đọc định danh trên main thread, không ghi identifier vào log.
11. Kiểm thử denied, restricted, ID toàn số 0, không có Google Play services, reset/xóa ID, app lifecycle, đổi tài khoản, revocation và network queue.
12. Lập sơ đồ luồng dữ liệu, quyết định cho từng tình huống, ma trận kiểm thử, checklist phát hành và bài tập thực hành.

**Bối cảnh mô-đun:** Bài thuộc chương **Quyền và riêng tư**, dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu ngoại tuyến và tác vụ nền. Phần này cũng giúp đánh giá một SDK quảng cáo đa nền tảng có xử lý dữ liệu phù hợp trên cả hai hệ điều hành hay không. Không có ghi chú đặc biệt bổ sung.

**Điều kiện quan trọng:** Chủ đề là **khi ứng dụng có nhu cầu quảng cáo hoặc theo dõi**, không phải mặc định mọi ứng dụng phải triển khai tracking. Giải pháp có thể đúng nhất là **không thu thập định danh quảng cáo**.

**Tình huống xuyên suốt:** Ứng dụng giả định **FieldReports** hỗ trợ nhân viên lập biên bản hiện trường. Nhóm sản phẩm đang cân nhắc triển khai chiến dịch thu hút người dùng mới và đo hiệu quả quảng cáo, đồng thời phải bảo vệ báo cáo, ảnh, vị trí, dữ liệu ngoại tuyến và tài khoản doanh nghiệp. Nhóm phải chứng minh rằng SDK marketing không đọc dữ liệu nghiệp vụ ngoài mục đích đã công bố.

## 1. Vì sao phải hỏi “có thật sự cần?” trước khi thêm Advertising ID?

Một nhóm muốn biết chiến dịch nào mang người dùng đến FieldReports. Họ tích hợp SDK attribution và quảng cáo, thêm quyền `AD_ID` vào manifest, rồi đọc Advertising ID trên Android ngay khi app khởi động. Trên iOS, họ đọc IDFA và gửi cùng email hash, tên công trình và device characteristics để “phân tích chính xác hơn”.

Những giả định này có nhiều rủi ro:

- **Mục đích đo chiến dịch** có thể đạt được bằng cơ chế attribution bảo vệ quyền riêng tư mà không cần định danh cấp người dùng.
- **Apple ATT** áp dụng cho hành vi tracking theo định nghĩa của Apple, không chỉ cho việc đọc IDFA.
- **Android `AD_ID`** chỉ là khai báo quyền normal cho Google Play services Advertising ID trên những target/OS áp dụng, **không thay sự lựa chọn người dùng** và các nghĩa vụ consent/chính sách khác.
- Người dùng có thể **xóa hoặc reset** Advertising ID; ID không phải khóa ổn định của tài khoản.
- Dữ liệu của report, ảnh/vị trí và token không nên được âm thầm chuyển tới ad network.
- SDK bên thứ ba cũng là một phần của hành vi xử lý dữ liệu do nhà phát triển ứng dụng chịu trách nhiệm.

**Câu hỏi thiết kế:** Có cần nhắm quảng cáo cá nhân hóa, đo cài đặt chiến dịch ở mức tổng hợp, phân tích tính năng nội bộ, hay chống gian lận? Mỗi mục đích có giới hạn và công cụ khác nhau.

## 2. Những thuật ngữ dễ bị đánh đồng

| Thuật ngữ | Ý nghĩa | Dùng cho việc gì? |
| --- | --- | --- |
| **IDFA** | Identifier for Advertisers của hệ sinh thái Apple, qua AdSupport và ATT | Những use cases quảng cáo hợp lệ khi được phép |
| **AAID/GAID** | Google Play services Advertising ID, có thể reset/xóa | Các use cases quảng cáo theo chính sách Android/Google Play |
| **IDFV** | Identifier for Vendor trên nền tảng Apple | Một số use cases trong phạm vi vendor, **không phải IDFA thay thế** |
| **ANDROID_ID** | Android secure setting identifier, scope và reset semantics khác GAID | Không được dùng để vượt opt-out quảng cáo |
| **FID / installation ID** | Định danh một cài đặt hoặc ứng dụng theo cơ chế nhà cung cấp | Vận hành/phân tích phù hợp chính sách, không tự cấp phép tracking |
| **App Set ID** | Định danh nhóm ứng dụng từ cùng developer trong những điều kiện hỗ trợ của Play services | Một số nhu cầu không phải ads, theo hướng dẫn nền tảng |
| **Account ID** | Định danh người dùng trong backend | AuthN/AuthZ, không tự hợp lệ để chia sẻ ad network |
| **Ad attribution** | Xác định chiến dịch/kênh đóng góp vào chuyển đổi | Có thể dùng kỹ thuật tổng hợp hoặc privacy-preserving |
| **Tracking** | Liên kết dữ liệu cấp user/device qua các công ty/app/site cho những mục đích nằm trong chính sách tracking | Có thể cần ATT và các điều kiện khác |
| **Fingerprinting** | Suy ra định danh duy nhất từ tập tín hiệu thiết bị/mạng | Không phải cách hợp lệ để lách quyền tracking |
| **Consent / permission** | Một hay nhiều quyết định về xử lý dữ liệu, theo nền tảng và phạm vi | Không phải một biến Boolean áp cho mọi mục đích |

**Lưu ý:** Việc dùng cùng thuật ngữ “tracking” trong SDK, luật quyền riêng tư và chính sách nền tảng không bảo đảm phạm vi pháp lý hoàn toàn giống nhau. Cần xác định mục đích, luồng dữ liệu, bên nhận và chính sách của store/khu vực phân phối.

## 3. Ba mục đích marketing thường gặp

### 3.1. Đo lường tổng hợp chiến dịch

Ví dụ: “Trong tuần này, quảng cáo chiến dịch C mang lại khoảng bao nhiêu lượt cài đặt?” Nếu dùng một cơ chế attribution bảo vệ riêng tư và chỉ nhận aggregate/postback giới hạn, có thể **không cần** đọc IDFA hoặc GAID riêng lẻ.

### 3.2. Quảng cáo theo ngữ cảnh

Ví dụ: Hiển thị một banner về công cụ xây dựng trong màn hình nội dung liên quan mà không tạo hồ sơ liên ứng dụng. Cần xem ad SDK thực sự gửi gì, nhưng bản thân quảng cáo theo ngữ cảnh **không đồng nghĩa** tracking.

### 3.3. Remarketing và quảng cáo cá nhân hóa

Ví dụ: Liên kết sự kiện trong FieldReports với dữ liệu từ ứng dụng khác để nhắm quảng cáo ngoài app. Đây là mục đích nhạy cảm hơn, có thể nằm trong **định nghĩa tracking** của Apple và yêu cầu được cho phép trước khi hoạt động.

### 3.4. Analytics vận hành không phải tự động là quảng cáo

Các chỉ số hiệu năng, lỗi, tiến trình đồng bộ và số lượng bản nháp không nên đòi Advertising ID theo thói quen. Với analytics cần thiết, chọn sự kiện và định danh trong phạm vi tối thiểu, bảo vệ quyền riêng tư và xem xét các nghĩa vụ áp dụng; không tự kết luận mọi analytics đều được miễn mọi yêu cầu consent.

## 4. Bốn cổng phải qua trước khi thu thập/truyền dữ liệu

~~~mermaid
flowchart TD
    NEED["Mục đích hợp lệ, cần thiết?"] --> PURPOSE{"Có mục đích cụ thể?"}
    PURPOSE -- "Không" --> NO["Không thu thập Advertising ID"]
    PURPOSE -- "Có" --> PLATFORM["Kiểm tra chính sách nền tảng / OS"]
    PLATFORM --> USER["Kiểm tra lựa chọn và consent theo mục đích"]
    USER --> SDK["Đánh giá SDK/provider và dữ liệu gửi đi"]
    SDK --> GATE{"Tất cả điều kiện cần đều đạt?"}
    GATE -- "Không" --> SAFE["Không đọc/gửi identifier; fallback"]
    GATE -- "Có" --> MIN["Thu thập tối thiểu theo mục đích"]
    MIN --> RET["Retention, revoke, audit, deletion"]
~~~

**Bốn cổng:**

1. **Mục đích và mức cần thiết:** có cần identifier cấp user/device không?
2. **OS / platform:** iOS ATT, Android AD_ID và các hạn chế định danh, policy SDK/store.
3. **Lựa chọn người dùng và quy tắc áp dụng:** các consent/purpose choices, withdrawal, quy định khu vực.
4. **Quyền dữ liệu của bên nhận:** SDK nào nhận gì, vì mục đích nào, có onward sharing không?

**Chỉ khi tất cả yêu cầu liên quan đều được đáp ứng** mới có thể đi tiếp. ATT `authorized` **không đồng nghĩa** đã có mọi consent khác cần thiết. Android `AD_ID` đã khai báo **không đồng nghĩa** người dùng đồng ý nhắm mục tiêu.

## 5. Định nghĩa tracking theo chính sách Apple

Apple App Privacy mô tả tracking là việc **liên kết dữ liệu về người dùng/thiết bị thu từ ứng dụng của mình với dữ liệu từ ứng dụng, website hoặc tài sản ngoài ứng dụng của các công ty khác** để nhắm quảng cáo hoặc đo quảng cáo, hoặc chia sẻ dữ liệu cấp người dùng/thiết bị với data broker trong phạm vi chính sách.

Các ví dụ có thể cần ATT:

- Chia sẻ IDFA cho ad network để remarketing người dùng trên ứng dụng thuộc công ty khác.
- Chia sẻ email hash, user ID hoặc device graph ID để ghép dữ liệu giữa nhiều công ty.
- Một SDK analytics/deep-linking gom dữ liệu từ nhiều ứng dụng của các công ty để đo/nhắm quảng cáo.
- SDK SSO hoặc attribution thực hiện tracking dưới danh nghĩa bên thứ ba, dù app chủ không trực tiếp sử dụng số liệu đó.

**Quan trọng:** “Không trực tiếp đọc IDFA” không đủ để kết luận “không tracking”. Apple xét **cách dữ liệu được liên kết và chia sẻ**, bao gồm cả code bên thứ ba.

Nguồn: [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/), [Apple — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/).

### 5.1. Những điều không tự động được coi là tracking

Apple có mô tả một số trường hợp nằm ngoài định nghĩa tracking, ví dụ dữ liệu chỉ liên kết trong thiết bị và không được gửi đi theo cách nhận diện người dùng, hoặc một số trường hợp đặc biệt cho mục đích chống gian lận theo phạm vi chính sách.

**Không suy rộng** ngoại lệ: một SDK tự tuyên bố “fraud detection” vẫn cần xem mục đích thực, việc chia sẻ, hợp đồng bên nhận và chính sách hiện hành.

## 6. Apple ATT: khai báo và xin quyền là hai bước riêng

Với trường hợp cần ATT, iOS/iPadOS yêu cầu:

1. `NSUserTrackingUsageDescription` trong **Info.plist** với lý do rõ ràng và trung thực.
2. Sử dụng **AppTrackingTransparency** để kiểm tra `trackingAuthorizationStatus`.
3. Khi status là `.notDetermined` và có nhu cầu hợp lệ, gọi `ATTrackingManager.requestTrackingAuthorization`.
4. Chỉ thực hiện tracking và truy cập IDFA trong những điều kiện được phép.
5. Tôn trọng `.denied`, `.restricted` và thay đổi sau đó trong Settings.
6. Không dùng fingerprint hoặc identifier khác để lách quyết định.

Ví dụ purpose string:

~~~xml
<key>NSUserTrackingUsageDescription</key>
<string>Cho phép dùng dữ liệu hoạt động để đo và cá nhân hóa quảng cáo giữa các ứng dụng theo mô tả của chúng tôi.</string>
~~~

Đây chỉ là **ví dụ**. Nếu app chỉ thực hiện attribution tổng hợp không tracking, **không nên thêm ATT prompt như một bước mặc định**. Nếu thực tế có nhiều mục đích, purpose string và privacy disclosures phải khớp những hoạt động thật.

### 6.1. Chỉ khai báo không tạo được quyền

Giống camera permission, có key trong Info.plist **không có nghĩa** ATT đã `authorized`. Xcode build thành công cũng không chứng minh việc tracking hợp lệ.

### 6.2. Chỉ một prompt không thay tất cả lựa chọn

ATT là quyết định của OS cho tracking theo định nghĩa Apple. Lựa chọn cho marketing email, analytics, cookies, chia sẻ dữ liệu hoặc các mục đích theo luật áp dụng **có thể cần cơ chế khác**. Không dùng ATT như “đồng ý mọi thứ”.

## 7. Bốn trạng thái ATT cần xử lý đúng

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `.notDetermined` | Chưa có quyết định của người dùng trong flow OS | Chỉ xin khi tracking thật sự cần và UX phù hợp |
| `.authorized` | OS cho phép tracking theo ATT | Kiểm tra **thêm** privacy/purpose/SDK policy trước sử dụng |
| `.denied` | Người dùng từ chối | Không tracking, không đọc/gửi IDFA để tracking, không lách bằng ID khác |
| `.restricted` | Hệ thống/device policy giới hạn | Không tracking, cung cấp trải nghiệm không theo dõi |

`restricted` không đồng nghĩa người dùng cố tình từ chối; có thể do device/account/profile policy. Không cho rằng Settings luôn giải quyết được `restricted`.

### 7.1. ATT prompt có thể không xuất hiện

Ngay cả khi app gọi request, iOS có thể **không trình bày hộp thoại** trong một số điều kiện (ví dụ device restrictions, lựa chọn hệ thống, trạng thái trước đó hoặc điều kiện UI). App phải dựa vào **trạng thái được hệ thống trả về/đọc lại**, không suy “đã gọi hàm => đã được phép”.

### 7.2. Xin một lần với lý do rõ ràng

- Người dùng cần hiểu mục đích trước hộp thoại.
- Không bắn prompt trên splash screen khi chưa có ngữ cảnh.
- Không che tính năng thiết yếu chỉ vì người dùng không chấp thuận tracking, theo chính sách nền tảng.
- Không thưởng/phạt gây ép buộc để buộc ấn Allow.
- Nếu user denied, không tự liên tục bật request ở mỗi lần mở app.

## 8. Swift: một coordinator xin ATT theo tương tác người dùng

Ví dụ Swift minh họa cho ứng dụng **thật sự cần theo dõi** và đã hoàn tất bước giải thích:

~~~swift
import AppTrackingTransparency
import Foundation

enum TrackingGateOutcome: Sendable {
    case authorized
    case denied
    case restricted
    case notDecided
}

@MainActor
func requestTrackingIfUserInitiated() async -> TrackingGateOutcome {
    let current = ATTrackingManager.trackingAuthorizationStatus

    let finalStatus: ATTrackingManager.AuthorizationStatus
    if current == .notDetermined {
        finalStatus = await withCheckedContinuation { continuation in
            ATTrackingManager.requestTrackingAuthorization { result in
                continuation.resume(returning: result)
            }
        }
    } else {
        finalStatus = current
    }

    switch finalStatus {
    case .authorized: return .authorized
    case .denied: return .denied
    case .restricted: return .restricted
    case .notDetermined: return .notDecided
    @unknown default: return .notDecided
    }
}
~~~

**Cách dùng đúng:** UI gọi hàm khi user đang ở flow marketing/tracking phù hợp, app đang trong trạng thái có thể trình bày prompt, và Info.plist có purpose string hợp lệ.

**Điều hàm chưa làm:**

- Chưa quyết định purpose consent/legitimate policy ngoài ATT.
- Chưa khởi tạo ad SDK.
- Chưa đọc IDFA.
- Chưa xử lý analytics queue hoặc rút lại dữ liệu cũ.
- Chưa có logic app lifecycle/scene chống nhiều request song song.
- Chưa lưu vết consent theo yêu cầu riêng tư.

Không coi `.authorized` là cho phép gửi ngay mọi thuộc tính của người dùng cho mọi đối tác quảng cáo.

## 9. iOS: đọc IDFA chỉ sau khi qua cổng cần thiết

Apple cung cấp `ASIdentifierManager.shared().advertisingIdentifier` qua **AdSupport**. Trên iOS/iPadOS 14.5+, IDFA thông thường trả **UUID toàn số 0** nếu ứng dụng chưa nhận được authorization phù hợp hoặc thuộc một số tình huống bị hạn chế.

Ví dụ:

~~~swift
import AppTrackingTransparency
import AdSupport
import Foundation

func idfaIfAllowedForApprovedPurpose(
    purposeApproved: Bool
) -> UUID? {
    guard purposeApproved else { return nil }
    guard ATTrackingManager.trackingAuthorizationStatus
        == .authorized
    else { return nil }

    let identifier =
        ASIdentifierManager.shared().advertisingIdentifier
    let zero = UUID(uuidString:
        "00000000-0000-0000-0000-000000000000"
    )!

    return identifier == zero ? nil : identifier
}
~~~

**Không xuất UUID ra log.** `purposeApproved` là kết quả một **privacy gate thực sự** của sản phẩm chứ không phải boolean mặc định `true`; chỉ truyền ID tới SDK/provider đã được đánh giá và theo mục đích hợp lệ.

### 9.1. Tại sao phải xử lý all-zero?

IDFA toàn số 0 không phải một user ID dùng được. Không lưu “all zero” như một người dùng chung, không dùng làm khóa bảng attribution hoặc tự chuyển sang IDFV/fingerprint.

### 9.2. Không lưu IDFA làm tài khoản định danh

Apple khuyến nghị không cần lưu advertising identifier lâu dài: có thể đọc lại qua API khi cần và được phép. Người dùng có thể thay đổi tracking permission; IDFA có thể thay đổi hoặc không sẵn có.

## 10. ATT bị thu hồi trong khi ứng dụng chạy

Người dùng có thể vào Settings và tắt quyền tracking sau khi đã cho phép.

Nếu app tiếp tục:

~~~text
atLaunch:
    trackingAllowed = true
    cache IDFA forever

onResume:
    send queued tracking events with cached IDFA
~~~

thì sai. Permission/consent không phải giá trị bất biến suốt đời app.

**Cần làm:**

1. Đọc lại `trackingAuthorizationStatus` khi ứng dụng foreground/scene active trong thời điểm liên quan.
2. Cập nhật trạng thái privacy gate.
3. Nếu không còn đủ điều kiện, **dừng thu thập và truyền tracking mới**.
4. Bỏ, cô lập hoặc xử lý các queued tracking events theo chính sách đã công bố.
5. Xem khả năng xóa/restrict dữ liệu đã gửi cho đối tác theo retention/yêu cầu áp dụng.
6. Không để callback SDK cũ gửi sự kiện từ phiên đã bị tắt.
7. Không chuyển sang một persistent identifier khác để tái liên kết lịch sử.

**Giới hạn thực tế:** Một yêu cầu HTTP đã rời thiết bị không thể được thu hồi bằng việc hủy coroutine. Cần cơ chế phía server/đối tác để xử lý dữ liệu tồn tại và quy trình withdrawal.

## 11. Android: Advertising ID (AAID/GAID) là gì?

Google Play services cung cấp một **advertising identifier** có khả năng reset hoặc xóa bởi người dùng. Trong một số tài liệu, ID này được gọi là **AAID** hoặc **GAID**.

Đặc điểm:

- Phục vụ use cases quảng cáo theo chính sách Google Play.
- Không phải ID duy nhất bất biến của phần cứng.
- Người dùng có thể reset/xóa trong Settings theo OS/Play services.
- Khi người dùng xóa hoặc opt out theo mô hình hiện hành, API có thể trả **chuỗi toàn số 0**.
- Có thể không tồn tại trên thiết bị không có dịch vụ Google Play tương thích.
- Không nên được dùng làm account ID, khóa mã hóa, primary key cho dữ liệu nghiệp vụ hay phương án tự động khôi phục đăng nhập.

### 11.1. Khác biệt giữa Google Play services AD_ID và Android Ad Services

`com.google.android.gms.permission.AD_ID` liên quan đến **Google Play services Advertising ID**.

Các lớp/permission `android.adservices.*` trong **Ad Services / Privacy Sandbox** là cơ chế khác, không nên nhầm chỉ vì cùng xuất hiện chữ “Ad ID”. Đặc biệt, Google đã đánh dấu **Privacy Sandbox trên Android deprecated từ ngày 17/10/2025**. Không chọn Topics/Attribution Reporting/Protected Audience Android Privacy Sandbox làm kiến trúc mới mặc định mà không kiểm tra lại trạng thái và lộ trình thực tế.

Nguồn: [Android Developers — Android 13 behavior changes](https://developer.android.com/about/versions/13/behavior-changes-13), [Google — Privacy Sandbox on Android](https://developers.google.com/admob/android/privacy/sandbox).

## 12. Android: AD_ID trong AndroidManifest.xml

Với ứng dụng dùng **Google Play services Advertising ID** và target **Android 13 / API 33 trở lên**, cần khai báo:

~~~xml
<uses-permission
    android:name="com.google.android.gms.permission.AD_ID" />
~~~

Đây là **normal permission**, không phải hộp thoại runtime giống `CAMERA` hoặc iOS ATT. Nếu permission không được khai báo khi yêu cầu của platform áp dụng, API trả ID toàn số 0 theo hợp đồng Google.

### 12.1. Manifest merge từ SDK

Một SDK quảng cáo như Google Mobile Ads SDK có thể khai báo `AD_ID` trong **library manifest**. Quyền có thể xuất hiện ở merged manifest ngay cả khi app manifest không chứa dòng này.

Vì vậy:

1. Kiểm tra **merged manifest của mọi build variant/flavor**.
2. Lập danh sách SDK cần AD_ID và lý do.
3. Nếu **không có use case hợp lệ**, xem xét bỏ quyền hoặc loại SDK thu thập ID.
4. Không coi việc xóa permission là biện pháp duy nhất: một SDK vẫn có thể thu thập **định danh/dữ liệu khác**.
5. Đồng bộ Google Play Console declarations/Data safety với hành vi runtime thực tế.

Đối với app không dùng Advertising ID và cần chặn quyền từ dependency, Android manifest merger có hỗ trợ `tools:node="remove"`:

~~~xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission
        android:name="com.google.android.gms.permission.AD_ID"
        tools:node="remove" />
</manifest>
~~~

**Chỉ áp dụng khi đã xác nhận sản phẩm và SDK không cần quyền này.** Thao tác không thay consent/SDK audit, và phải xác minh merged manifest cuối cùng.

## 13. Android: đọc Advertising ID bằng API phù hợp

Google Play services có `AdvertisingIdClient.getAdvertisingIdInfo(context)`, trả về `Info` với:

- `id`;
- `isLimitAdTrackingEnabled`.

**Không gọi trên main thread**: API có thể block và báo lỗi nếu bị gọi từ UI thread. Cần kiểm tra Android target, Play services version và dependency.

### 13.1. Kotlin ví dụ với gate và xử lý ID unavailable

~~~kotlin
import android.content.Context
import com.google.android.gms.ads.identifier.AdvertisingIdClient
import com.google.android.gms.common.GooglePlayServicesNotAvailableException
import com.google.android.gms.common.GooglePlayServicesRepairableException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException

private const val ZERO_AD_ID =
    "00000000-0000-0000-0000-000000000000"

sealed interface AdIdentifierOutcome {
    data class Available(val value: String) : AdIdentifierOutcome
    data object NotPermitted : AdIdentifierOutcome
    data object Unavailable : AdIdentifierOutcome
}

interface AdsPurposePolicy {
    fun mayReadAdvertisingIdentifier(): Boolean
}

suspend fun readAdIdIfAllowed(
    context: Context,
    policy: AdsPurposePolicy
): AdIdentifierOutcome = withContext(Dispatchers.IO) {
    if (!policy.mayReadAdvertisingIdentifier()) {
        return@withContext AdIdentifierOutcome.NotPermitted
    }

    try {
        val info = AdvertisingIdClient.getAdvertisingIdInfo(context)
        val value = info.id

        if (
            info.isLimitAdTrackingEnabled ||
            value.isNullOrBlank() ||
            value == ZERO_AD_ID
        ) {
            AdIdentifierOutcome.Unavailable
        } else {
            AdIdentifierOutcome.Available(value)
        }
    } catch (e: CancellationException) {
        throw e
    } catch (e: IOException) {
        AdIdentifierOutcome.Unavailable
    } catch (e: GooglePlayServicesNotAvailableException) {
        AdIdentifierOutcome.Unavailable
    } catch (e: GooglePlayServicesRepairableException) {
        AdIdentifierOutcome.Unavailable
    } catch (e: IllegalStateException) {
        AdIdentifierOutcome.Unavailable
    }
}
~~~

**Giới hạn đoạn mã:**

- Chỉ minh họa **lấy ID sau khi purpose gate cho phép**; policy phải được xây dựng từ lựa chọn người dùng và quy tắc áp dụng, không hardcode `true`.
- Không gửi `Available.value` tới network hoặc log nếu chưa kiểm tra đúng vendor/purpose.
- Khi result `Unavailable`, ứng dụng cần **đường không dùng ID**, không được tự tìm identifier thay thế.
- `AdvertisingIdClient` thuộc dependency của Google Play services; code yêu cầu dependency tương ứng và cấu hình manifest đúng.
- `context` có thể dùng application context khi không cần Activity.
- Trong production, thêm observability theo error code **không chứa ID** và kiểm thử provider unavailable.
- Không đọc lại ID liên tục trong một vòng lặp polling gây hao pin.

### 13.2. Vì sao không catch tất cả rồi trả chuỗi rỗng?

Bởi vì ứng dụng có thể nhầm `""`, `null`, all-zero và permission denial thành một user ID hoặc tạo nhiều dữ liệu không xác định. Sử dụng **sealed result** để biểu diễn `NotPermitted` và `Unavailable` rõ ràng; không để chuỗi raw lan sang tầng nghiệp vụ.

## 14. Android: reset/xóa ID và lựa chọn opt-out

Người dùng có thể:

- Reset advertising identifier theo chức năng hệ thống hiện có.
- Xóa Advertising ID trong Android Settings, khi đó API trả zeros.
- Áp đặt lựa chọn hạn chế/quyết định quảng cáo theo cài đặt và chính sách thiết bị.

**Không cố gắng liên kết ID mới với ID cũ** bằng cách dùng `ANDROID_ID`, IMEI, MAC, số seri, địa chỉ IP, fingerprint hay một bộ dấu hiệu persistent để vượt ý định reset.

Google khuyến nghị tôn trọng trạng thái advertising preferences và không nối các Advertising IDs đã reset mà không có cơ sở/consent phù hợp; theo chính sách Play, không dùng các định danh phần cứng persistent làm thay thế cho quảng cáo.

### 14.1. Đường xử lý khi ID không khả dụng

~~~text
ID available + purpose allowed:
    xử lý use case ads hợp lệ, dữ liệu tối thiểu

ID deleted / all zeros / opt-out:
    không tạo profile dựa trên ID
    không tìm identifier khác để thay
    dùng contextual/nonpersonalized behavior khi phù hợp

Google Play services unavailable:
    tính năng chính vẫn hoạt động
    không crash hoặc block login
~~~

**Đừng lưu AAID trong local database như khóa của report.** Nếu user reset ID, quan hệ dữ liệu nghiệp vụ không được vỡ.

## 15. iOS và Android có cùng mục tiêu riêng tư nhưng khác cơ chế

| Tiêu chí | iOS/iPadOS | Android có Google Play services |
| --- | --- | --- |
| Advertising identifier | **IDFA** | **Advertising ID (AAID/GAID)** |
| API điển hình | `ASIdentifierManager` (AdSupport) | `AdvertisingIdClient` |
| Cổng OS quan trọng | **ATT** cho tracking/IDFA theo phạm vi chính sách | `AD_ID` normal permission khi target/API áp dụng |
| Hộp thoại xin quyền tracking | `ATTrackingManager.requestTrackingAuthorization` khi cần | **Không** có hộp thoại runtime tương đương chỉ vì `AD_ID` |
| Trạng thái không được dùng ID | ATT denied/restricted/notDetermined và trường hợp IDFA zeros | ID deleted/opt-out/zeros/permission missing/provider unavailable |
| Người dùng đổi lựa chọn | Settings > Privacy & Security > Tracking (theo OS) | Settings > Privacy/Ads và lựa chọn theo OS/Play services |
| Identifier có thể đổi? | Có thể không khả dụng/khác theo trạng thái và lifecycle | Có thể reset hoặc xóa |
| Fingerprinting để lách | **Không được phép** | Không dùng identifier khác để vượt privacy/reset policy |
| SDK bên thứ ba | Đánh giá ATT, App Privacy, privacy manifests | Đánh giá AD_ID merged manifest, Play Data safety, SDK privacy |
| Measurement ít theo dõi | **AdAttributionKit** theo use case | Aggregate/channel measurement và các giải pháp hiện hành; lưu ý Android Privacy Sandbox deprecated |
| Có backend AuthZ khi dùng app nghiệp vụ? | Có | Có |

**Không dùng cùng một boolean `adTrackingGranted` cho cả hai nền tảng.** Hệ điều hành, user controls, pháp lý và SDK có mô hình khác nhau. Một abstraction đa nền tảng nên giữ chi tiết platform.

## 16. AdAttributionKit: đo chiến dịch mà không cần IDFA

Apple cung cấp **AdAttributionKit**, giúp đo cài đặt/re-engagement qua **postbacks và tín hiệu giới hạn theo ngưỡng riêng tư**, không tạo nhận dạng cá nhân liên ứng dụng như IDFA-based tracking.

Tài liệu Apple nêu **không cần ATT** chỉ để dùng các attribution APIs bảo vệ riêng tư này. Nhưng nếu app **đồng thời** thực hiện tracking bằng SDK khác, các yêu cầu ATT vẫn áp dụng.

~~~mermaid
sequenceDiagram
    participant AD as Mạng quảng cáo
    participant STORE as Hệ thống attribution
    participant APP as App được quảng cáo
    participant REPORT as Backend báo cáo
    AD->>STORE: Đăng ký/phân phối chiến dịch hỗ trợ
    STORE->>APP: Cài đặt / mở app theo flow nền tảng
    APP->>STORE: Báo conversion values theo API
    STORE-->>AD: Postback giới hạn dữ liệu và bảo vệ riêng tư
    AD->>REPORT: Báo cáo campaign-level
    Note over APP,REPORT: Không đòi app đọc IDFA chỉ để dùng API này
~~~

### 16.1. Attribution không phải user tracking tùy ý

Các postbacks có giới hạn:

- Không cung cấp chi tiết cấp người dùng tùy ý.
- Có thể bị trì hoãn hoặc giới hạn theo các ngưỡng riêng tư.
- Không đảm bảo phân bổ chính xác từng người dùng cho từng quảng cáo.
- Yêu cầu cấu hình publisher/advertiser/network và xác minh postback theo tài liệu.

**Không** tạo fingerprint để “bù” phần dữ liệu thiếu do privacy threshold.

### 16.2. SKAdNetwork và AdAttributionKit

SKAdNetwork là hệ thống attribution bảo vệ quyền riêng tư đã có trước đó; AdAttributionKit tiếp tục mở rộng một số khả năng. Khi triển khai, kiểm tra **phiên bản iOS, network support và tài liệu App Store** thay vì coi hai API giống hệt hoặc tự tuyên bố một API đã xóa bỏ mọi compatibility needs.

## 17. Privacy Sandbox trên Android: chú ý trạng thái deprecated

Một số tài liệu cũ trình bày Privacy Sandbox trên Android, gồm:

- Topics API;
- Attribution Reporting API;
- Protected Audience API và các khái niệm liên quan.

**Trạng thái hiện hành cần ghi đúng:** Theo tài liệu Google được kiểm tra tháng 12/2026, **Privacy Sandbox trên Android đã được đánh dấu deprecated từ ngày 17/10/2025**. Do đó:

1. Không dùng các hướng dẫn cũ về Topics/Attribution Reporting như roadmap mặc định cho dự án mới.
2. Không đồng nhất `com.google.android.gms.permission.AD_ID` với Ad Services permissions.
3. Không đặt toàn bộ chiến lược marketing phụ thuộc các API đã deprecated.
4. Kiểm tra SDK/vendor và platform status trước khi ra quyết định thực tế.
5. Ưu tiên chỉ số tổng hợp, contextual ads và giải pháp measurement được hỗ trợ thật sự.

Nguồn: [Google — Privacy Sandbox on Android SDK documentation](https://developers.google.com/admob/android/privacy/sandbox), [Privacy Sandbox feature status](https://privacysandbox.google.com/overview/status).

## 18. “Có quảng cáo” không đồng nghĩa “phải theo dõi người dùng”

Có thể hiển thị quảng cáo hoặc đo hiệu quả ở những mức độ khác nhau:

| Mục tiêu | Cần identifier cá nhân cấp device? | Hướng ít xâm phạm |
| --- | --- | --- |
| Hiển thị nội dung tài trợ phù hợp chủ đề trang | Không nhất thiết | Contextual ad selection |
| Đếm lượt hiện banner | Không nhất thiết | Counter tổng hợp và giới hạn retention |
| Đo chiến dịch cài app trên iOS | Không nhất thiết | AdAttributionKit |
| Theo dõi phễu onboarding nội bộ | Không nhất thiết | Events tối thiểu/aggregate, không cross-company join |
| Remarketing người dùng trên app khác | Có thể cần tracking | Chỉ khi policy, ATT/consent và SDK gate cho phép |
| Chống lạm dụng đăng nhập | Không nên dùng Advertising ID làm định danh mặc định | Play Integrity/App Attest/rate limits, rủi ro có hạn |
| Khôi phục offline draft | Không | Account-scoped storage và sync ID |
| Phân quyền báo cáo | Không | Backend AuthN/AuthZ |

Nếu sản phẩm chỉ cần **đếm số lượt cài từ một chiến dịch**, bắt người dùng cấp tracking để mở báo cáo là lựa chọn không phù hợp với mục tiêu.

## 19. Consent và tracking permission không phải cùng một thứ

Một hệ thống có thể có ít nhất ba loại tín hiệu:

~~~text
PlatformSignal:
    iOS ATT: authorized / denied / restricted / notDetermined
    Android Ad ID: available / zeros / opt-out / unavailable

PurposeDecision:
    personalized_ads: allowed / denied / unknown
    cross_app_measurement: allowed / denied / unknown
    optional_analytics: allowed / denied / unknown

Governance:
    vendor_approved: yes / no
    geography_policy_pass: yes / no
    privacy_disclosure_current: yes / no
    retention_policy_pass: yes / no
~~~

**Không được** tự suy `purposeDecision=allowed` chỉ vì Android có ID hoặc Apple ATT authorized. Các điều kiện về consent, cơ sở pháp lý, notice, age/device policy và store policy **phụ thuộc ngữ cảnh**.

### 19.1. Không dùng default consent rộng

Sai:

~~~text
marketingConsent = true

if ATT == authorized OR Android has AD_ID:
    marketingConsent = true
~~~

Đúng hơn: một **privacy decision engine** xét các tín hiệu áp dụng theo mục đích. Quyết định `Unknown` cần fail closed với việc thu thập không thiết yếu.

### 19.2. Tách consent theo mục đích

Ví dụ người dùng cho phép đo lỗi ứng dụng nhưng từ chối quảng cáo cá nhân hóa. Không biến lựa chọn analytics thành sự đồng ý dùng email hash hoặc IDFA cho remarketing.

## 20. Privacy gate chạy trước SDK và trước request mạng

~~~mermaid
flowchart TD
    START["App startup"] --> CORE["Khởi tạo tính năng cốt lõi"]
    CORE --> POLICY["Đọc privacy choices & OS state"]
    POLICY --> DEC{"Có mục đích/quyền cần thiết?"}
    DEC -- "Không" --> DISABLED["Ads tracking SDK ở chế độ không theo dõi / không khởi tạo"]
    DEC -- "Có" --> REVIEW["Kiểm tra SDK vendor và data scope"]
    REVIEW --> INIT["Khởi tạo SDK theo cấu hình được phép"]
    INIT --> EVENTS["Chỉ chuyển events phù hợp"]
    EVENTS --> CHECK{"Consent/OS vẫn cho phép?"}
    CHECK -- "Không" --> STOP["Stop/disable SDK, xử lý queue"]
    CHECK -- "Có" --> EVENTS
~~~

**Rủi ro khởi tạo quá sớm:** SDK có thể gửi device data ngay tại `initialize()` dù app chưa chủ động gọi “track event”. Việc gọi API `setConsent(false)` **sau initialization** có thể đã quá muộn nếu SDK gửi dữ liệu trước đó.

### 20.1. Ba điều phải xác minh với mỗi vendor

1. SDK có **đảm bảo không thu thập/sử dụng identifier trước consent** không?
2. Có **mode không personalized/không tracking** thực sự, hay phải trì hoãn khởi tạo?
3. Có API **stop collection, delete queued events, reset identifiers và request deletion** không?

Nếu vendor không cung cấp contract rõ, hãy coi tích hợp chưa đủ điều kiện phát hành cho mục đích nhạy cảm.

### 20.2. Remote config không thay consent

Feature flag có thể tắt SDK cho toàn bộ người dùng. Tuy nhiên:

- App không được gửi identifier để **hỏi remote config** trước khi có quyền.
- Flag `enableTracking=true` không thể vượt OS denied hoặc user opt-out.
- Khi flag thay đổi trong background, phải xử lý event queue và SDK state.
- Quyết định privacy gate không nên phụ thuộc mạng cho đường **từ chối**.

## 21. Kotlin: một policy gate thay vì gọi SDK thẳng từ Activity

Pseudocode typed model (không phụ thuộc SDK cụ thể):

~~~kotlin
enum class AdsPurpose {
    CONTEXTUAL,
    PERSONALIZED,
    CROSS_APP_MEASUREMENT
}

enum class UserChoice {
    ALLOWED,
    DENIED,
    UNKNOWN
}

data class PrivacyContext(
    val userChoice: Map<AdsPurpose, UserChoice>,
    val vendorApproved: Boolean,
    val noticesCurrent: Boolean,
    val policyValid: Boolean
)

sealed interface AdsDecision {
    data object AllowContextualOnly : AdsDecision
    data object AllowIdentifierBasedUse : AdsDecision
    data object BlockNonEssential : AdsDecision
}

fun decideAdvertisingUse(
    purpose: AdsPurpose,
    context: PrivacyContext,
    platformAllowsIdentifier: Boolean
): AdsDecision {
    if (!context.vendorApproved ||
        !context.noticesCurrent ||
        !context.policyValid
    ) {
        return AdsDecision.BlockNonEssential
    }

    if (purpose == AdsPurpose.CONTEXTUAL) {
        return AdsDecision.AllowContextualOnly
    }

    if (context.userChoice[purpose] != UserChoice.ALLOWED) {
        return AdsDecision.BlockNonEssential
    }

    return if (platformAllowsIdentifier) {
        AdsDecision.AllowIdentifierBasedUse
    } else {
        AdsDecision.BlockNonEssential
    }
}
~~~

**Không dùng trực tiếp hàm này để quyết định pháp lý trong production**; nó là ví dụ minh họa những cổng logic. “Contextual” vẫn có thể gửi thông tin tới ad vendor và có nghĩa vụ privacy/disclosure riêng. `platformAllowsIdentifier` trên Android phải phản ánh việc AD_ID thực sự khả dụng và user controls; trên iOS phải bao gồm ATT tương ứng, không chỉ IDFA nonzero.

### 21.1. Tính tối thiểu

Code tầng nghiệp vụ nên gọi:

~~~text
adsGateway.tryMeasureApprovedConversion(eventType)
~~~

thay vì:

~~~text
adsVendor.send(
    deviceId, emailHash, location,
    accountId, reportContents, allEvents
)
~~~

`adsGateway` kiểm tra purpose và data mapping trước khi trao dữ liệu cho SDK.

## 22. Swift: gate không cho IDFA vào SDK ngoài phạm vi

~~~swift
import AppTrackingTransparency
import Foundation

enum MarketingPurpose {
    case contextualAds
    case personalizedAds
    case crossCompanyMeasurement
}

struct MarketingPolicySnapshot {
    let personalizedAdsApproved: Bool
    let measurementApproved: Bool
    let vendorApproved: Bool
    let disclosureCurrent: Bool
}

func mayUseIDFA(
    purpose: MarketingPurpose,
    policy: MarketingPolicySnapshot
) -> Bool {
    guard policy.vendorApproved &&
          policy.disclosureCurrent else { return false }

    guard ATTrackingManager.trackingAuthorizationStatus
        == .authorized
    else { return false }

    switch purpose {
    case .contextualAds:
        return false
    case .personalizedAds:
        return policy.personalizedAdsApproved
    case .crossCompanyMeasurement:
        return policy.measurementApproved
    }
}
~~~

**Sử dụng:** `mayUseIDFA` chỉ là lớp gating tối thiểu, không tự thu thập. Nếu true, các module có quyền mới được gọi adapter đọc IDFA. Các yếu tố địa phương hóa, tuổi, lựa chọn vendor và chính sách retention phải được tích hợp thêm khi liên quan.

### 22.1. Tách responsibility

- **PlatformTrackingReader:** đọc trạng thái ATT, không gọi network.
- **PrivacyPreferencesRepository:** quản lý lựa chọn theo mục đích và version disclosure.
- **AdsSDKController:** khởi tạo/stop SDK có contract phù hợp.
- **EventRouter:** chỉ gửi event đã được map/approved.
- **RevocationCoordinator:** dừng collection và purge queue khi thay đổi.
- **Telemetry:** ghi kết quả/số đếm, không ghi IDFA.

## 23. Một state machine riêng tư có thể kiểm thử được

~~~mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> EVALUATING: Có use case hợp lệ
    EVALUATING --> WAITING_DECISION: Cần user/OS choice
    EVALUATING --> ALLOWED: Đủ policy và permission
    EVALUATING --> BLOCKED: Thiếu điều kiện
    WAITING_DECISION --> ALLOWED: Người dùng/OS đồng ý
    WAITING_DECISION --> BLOCKED: Từ chối / restricted
    ALLOWED --> REVALIDATING: Resume / Settings changed
    REVALIDATING --> ALLOWED: Điều kiện còn hiệu lực
    REVALIDATING --> REVOKED: Điều kiện không còn
    ALLOWED --> REVOKED: User rút consent trong app
    REVOKED --> BLOCKED: Stop collection + queue policy
    BLOCKED --> EVALUATING: User chủ động đổi lựa chọn
~~~

### 23.1. Event queuing cũng phải có trạng thái

~~~text
Event:
    NOT_COLLECTED
    ELIGIBLE_FOR_SEND
    WAITING_TRANSPORT
    SENT
    CANCELLED_BY_REVOCATION
    EXPIRED_BY_RETENTION
~~~

Không trộn events đã duyệt để gửi với raw events chưa được cấp quyền vào cùng queue không kiểm soát.

### 23.2. Khi người dùng đổi quyết định

- Không dùng bản cache `allowed=true` để tiếp tục gửi.
- Dừng job thu thập ở các nơi như location SDK, attribution SDK, event interceptors.
- Xử lý dữ liệu/queue chưa gửi theo policy.
- Thay đổi trạng thái adapter trước khi retry network.
- Có thể cần báo đối tác thực hiện deletion/withdrawal theo hợp đồng.

## 24. Quản lý SDK bên thứ ba: inventory và data-flow mapping

Mỗi SDK có thể thu thập dữ liệu từ:

- Các API advertising identifier.
- IP address, user agent, app/package metadata, device model.
- Sự kiện mở app, screen view, campaign parameters.
- Device/installation ID hoặc cookie.
- Email, số điện thoại, login user ID nếu app chuyển vào SDK.
- Location hoặc sensor data nếu tích hợp cung cấp.
- Deep-link/install referrer.
- Crash stack/diagnostic data.
- Đối tác downstream của vendor.

Bảng kiểm kê:

| Trường | Ví dụ cần ghi trong SDK inventory |
| --- | --- |
| SDK + phiên bản | Tên, dependency/version |
| Chủ sở hữu | Nhóm marketing/engineering |
| Purpose | Attribution, contextual ads, analytics |
| Dữ liệu đầu vào | Event type, campaign ID, IDFA/AAID nếu được phép |
| Dữ liệu tự thu | Auto collection, device signals, startup ping |
| Recipients | Vendor, subprocessor, bên nhận tiếp |
| Trigger | Initialization, foreground, event, background |
| Permission | ATT/AD_ID/other |
| Consent gate | Condition và thời điểm |
| Disable/purge API | Có, giới hạn |
| Retention/deletion | Hợp đồng và thời hạn |
| Store disclosure | App Privacy / Data safety categories |
| Test evidence | Network trace đã ẩn danh, consent states |

**Quan trọng:** Không chỉ xem wrapper app tự viết. SDK có thể thu dữ liệu **trước** khi app gọi `logEvent`.

## 25. Apple Privacy Manifest và trách nhiệm App Store

Khi phân phối ứng dụng Apple, cần kiểm tra:

- **App Privacy Details**: dữ liệu được thu thập, linked to user, used for tracking, purpose, bên thứ ba.
- **Privacy manifest** (`PrivacyInfo.xcprivacy`): các thông tin thu thập/usage theo khuôn mẫu, tracking domains và required-reason API khi áp dụng.
- **Third-party SDK requirements**: một số SDK yêu cầu privacy manifest và chữ ký theo danh sách Apple.
- **Required-reason APIs**: không dùng các API đặc thù chỉ để tạo fingerprint; khai báo lý do được phép phù hợp.
- **ATT**: yêu cầu permission khi tracking theo chính sách, không thay bởi manifest.
- **Store review**: điều app làm thật phải khớp disclosures và SDK data use.

**Không có privacy manifest** không đồng nghĩa “không theo dõi”. Ngược lại, chỉ bổ sung manifest cũng **không hợp pháp hóa** hoạt động tracking mà chưa được phép.

Nguồn: [Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/), [Apple — Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files), [Apple — Required reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api).

## 26. Google Play Data safety và Advertising ID declaration

Trên Google Play, cần đối chiếu:

1. **Advertising ID declaration** và merged manifest (có `AD_ID` không).
2. **Data safety form**: những loại dữ liệu app và các SDK thu/chia sẻ, bảo mật, mục đích và tùy chọn xóa.
3. **User Data policy** và disclosure/consent nếu áp dụng.
4. Các quy định ad SDK, trẻ em, nội dung nhạy cảm hoặc nhóm ứng dụng đặc biệt nếu liên quan.
5. Vòng đời AD_ID reset/delete/opt-out; không thay bằng persistent ID để lách.
6. Các yêu cầu khu vực khi app xử lý dữ liệu phục vụ quảng cáo.

### 26.1. Merged manifest gây sự cố âm thầm

Ví dụ nhóm đã bỏ mọi dòng `AD_ID` trong app manifest nhưng dependency ad SDK tự thêm quyền. QA cần kiểm tra **artifact cuối**, không dựa trên lời khẳng định “chúng tôi không khai báo quyền”.

### 26.2. Data safety không thay runtime behavior

Điền form đúng không giúp việc app gửi ID khi user denied trở nên hợp lệ. Phải có network tests, SDK lifecycle checks và policy gate.

Nguồn: [Google Play Console — Advertising ID](https://support.google.com/googleplay/android-developer/answer/6048248), [Google Play — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469), [Android — Best practices for unique identifiers](https://developer.android.com/identity/user-data-ids).

## 27. Fingerprinting và những đường vòng bị cấm hoặc rủi ro cao

Các cách sai:

~~~text
ATT denied / GAID deleted
→ thử ANDROID_ID
→ thử IDFV
→ ghép IP + model + timezone + fonts
→ hash(email) rồi dùng làm cross-app stable ID
→ nối ID mới với ID cũ trong backend
→ gửi device graph ID qua SDK khác
~~~

**Không làm như vậy.** Đổi tên một identifier hoặc dùng hash không thay bản chất một tracking ID. Nếu hệ thống liên kết cùng người dùng giữa nhiều app/công ty cho mục đích thuộc tracking, vẫn phải đánh giá ATT, consent và chính sách liên quan.

### 27.1. Hash email không làm mất khả năng nhận diện

Email chuẩn hóa rồi SHA-256 vẫn có thể được dùng làm **pseudonymous matching key** giữa các công ty. Hash không biến định danh cá nhân thành dữ liệu vô hại hoặc thành một ngoại lệ ATT tự động.

### 27.2. Không dùng device telemetry để nhận diện lại

Dữ liệu như IP, UA, locale, screen size, installed apps, thời gian hoạt động hoặc thuộc tính trình duyệt có thể tạo fingerprint. Không thu một tập tín hiệu để **tái nhận diện** người đã từ chối tracking.

### 27.3. Dùng identifier khác cho chức năng khác

Một application-scoped ID phục vụ lưu nháp hoặc phát hiện lỗi có thể hợp lệ theo chính sách và mục đích. Nhưng **không chuyển công dụng** nó thành một định danh quảng cáo thay GAID/IDFA khi các tín hiệu tracking không cho phép.

## 28. IDFV, App Set ID, FID: khi nào không phải thay thế Advertising ID?

| ID/cơ chế | Phạm vi | Cảnh báo |
| --- | --- | --- |
| **IDFV** | Vendor scope trên Apple | Không dùng để vượt ATT khi linking theo chính sách tracking |
| **App Set ID** | Nhóm ứng dụng cùng developer theo Google Play services policy | Không dùng làm GAID fallback để theo dõi quảng cáo |
| **Firebase installation ID** | Installation scope cho các dịch vụ phù hợp | Không chia sẻ sang ad network để tạo hồ sơ trái lựa chọn |
| **App-generated UUID** | Ứng dụng tự tạo với lifecycle riêng | Không coi là quyền tracking tự động |
| **Account ID** | Backend identity | Không xuất cho third-party ads nếu chưa có cơ sở phù hợp |
| **Play Integrity / App Attest** | Tín hiệu chống lạm dụng/attestation | Không là quảng cáo identifier; bảo vệ riêng tư khi thu telemetry |

**Bài học thiết kế:** Chọn identifier phù hợp với **mục đích không quảng cáo** khi thật sự cần. Không dùng một ID làm tất cả.

## 29. Khi có nhiều tài khoản trên một thiết bị

FieldReports được dùng bởi An (tổ chức X) và Bình (tổ chức Y) trên cùng điện thoại.

- IDFA/GAID có phạm vi platform/device khác với account ID.
- App không nên lưu một bản đồ `device advertising id → mọi account/report`.
- Khi An logout, sự kiện có chứa dữ liệu nghiệp vụ An không được tự phát đi trong phiên Bình.
- Nếu Bình không chấp thuận marketing purpose trong sản phẩm, một preference của An không tự áp cho Bình.
- Privacy gate phải xác định **scope của lựa chọn**: theo thiết bị, theo app, theo tài khoản, theo tenant hoặc theo vendor.
- Trạng thái ATT là **app/OS-level**, không phải permission riêng cho từng tài khoản doanh nghiệp.
- Những event tracking đã xếp hàng phải có **purpose/version/owner context**, tránh dùng trạng thái current account để diễn giải dữ liệu cũ.

### 29.1. Rủi ro khi gắn IDFA/AAID với account

Nếu một ad vendor nhận report title, email và advertising ID, có thể xuất hiện liên kết dữ liệu ngoài mục đích đo chiến dịch. Thiết kế nên cấm đưa nội dung báo cáo, ảnh, vị trí công trình, session tokens và customer IDs tới ad SDK trừ khi có use case được phê duyệt cụ thể và đủ điều kiện.

## 30. Tác vụ nền, mạng và hàng đợi sự kiện

Một event measurement có thể được tạo khi app foreground nhưng gửi đi khi app background. Trong khoảng đó:

- User tắt tracking trong Settings.
- User rút một purpose consent.
- Remote policy tắt vendor.
- Account đã logout.
- SDK version nâng cấp và thay data collection behavior.
- Device offline khiến sự kiện hết retention.

**Không dựa vào “đã allowed khi tạo event” để tự động gửi trong mọi trường hợp.** Trước gửi, kiểm tra policy hiện hành và quy tắc retention.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as App / privacy gate
    participant Q as Event queue
    participant SDK as SDK / ad vendor
    U->>APP: Cho phép mục đích đo lường
    APP->>Q: Chỉ lưu sự kiện được phép
    Note over Q: Thiết bị mất mạng
    U->>APP: Thu hồi mục đích
    APP->>Q: Cancel/delete event cần tracking
    APP->>SDK: Stop/reset theo API hỗ trợ
    Note over Q,SDK: Không replay tracking queue sau revoke
~~~

### 30.1. Người dùng denied ngay trước khi response về

Nếu request đã gửi, app có thể không thể rút gói mạng. Thiết kế cần **giảm thu thập từ đầu**, kiểm tra gate trước mỗi enqueue/send và có quy trình xử lý dữ liệu phía server/vendor.

### 30.2. Không truyền token và dữ liệu báo cáo qua SDK quảng cáo

Ad SDK không cần access/refresh token FieldReports. Mọi event bridge phải có **allowlist thuộc tính** và unit tests. Không đưa toàn bộ `User`, `Report` hoặc `Session` object vào SDK chỉ để lấy campaign ID.

## 31. UX: trình bày lựa chọn trung thực và không ép buộc

Một hướng thiết kế:

~~~text
Người dùng vào phần Tùy chọn quyền riêng tư
→ Đọc mô tả mục đích đo chiến dịch
→ Chọn cho phép / không cho phép mục đích liên quan
→ Nếu tính năng yêu cầu tracking trên iOS:
      khi phù hợp, hiển thị ATT của hệ thống
→ Nếu không cho:
      tiếp tục dùng tính năng cốt lõi
      dùng quảng cáo theo ngữ cảnh / đo tổng hợp khi phù hợp
~~~

Các tiêu chí UX:

- Không mặc định nút Allow nổi bật còn Decline bị ẩn sâu.
- Không dùng thông điệp kiểu “Không đồng ý thì không được xem báo cáo” khi tracking không cần cho tính năng.
- Không hiện ATT prompt liên tục sau denied.
- Phân biệt quyền theo dõi trên OS với lựa chọn marketing của sản phẩm.
- Cung cấp đường thay đổi lựa chọn trong app, đồng thời giải thích nơi chỉnh quyền OS.
- Không tiết lộ email, profile hay lịch sử quảng cáo trong notification Lock Screen.
- Với TalkBack/VoiceOver, mọi lựa chọn phải có label và thứ tự focus rõ.

### 31.1. Rationale khác consent

Một màn hình giải thích mục đích trước ATT có thể giúp người dùng hiểu, nhưng **không thay** ATT dialog. Bản thân việc bấm “Tiếp tục” trên pre-prompt **không phải** authorization của OS.

## 32. Quyền riêng tư và pháp luật theo khu vực phân phối

Trên các khu vực khác nhau, hoạt động xử lý định danh quảng cáo có thể chịu:

- Quy định bảo vệ dữ liệu cá nhân và đồng ý xử lý.
- Quy tắc về thiết bị, tracking technologies, online advertising và profiling.
- Chính sách bảo vệ trẻ em/người dùng chưa thành niên.
- Nghĩa vụ cung cấp notice và khả năng rút lại lựa chọn.
- Nghĩa vụ hợp đồng đối với đối tác quảng cáo và bên xử lý dữ liệu.

**Không có một công thức pháp lý duy nhất cho mọi quốc gia/loại app.** ATT được cấp hoặc Android AD_ID có mặt **không thay** đánh giá pháp lý và privacy review. Cách thiết kế tối thiểu hóa dữ liệu, purpose-specific gating và vendor inventory giúp giảm rủi ro nhưng không tự bảo đảm tuân thủ toàn diện.

### 32.1. EU và giao diện ATT

Apple đã bổ sung những cơ chế mô tả thông tin theo ngữ cảnh trong ATT tại một số khu vực, bao gồm tùy chọn **Additional Information** trong EU theo API/availability tương ứng. Không hardcode giả định “prompt ATT luôn chỉ có giao diện cũ” khi triển khai theo khu vực/OS.

Tham khảo trực tiếp API `ATTrackingManager` và availability của bản SDK đang dùng thay vì chép một ảnh hộp thoại cố định.

## 33. Kiểm thử không được chỉ dựa vào UI permission dialog

Để chứng minh một SDK không tracking trước consent, cần kiểm tra:

1. **Manifest/plist/privacy manifest** và SDK inventory.
2. App startup không có event/identifier không được phép.
3. `ATTrackingManager` states và Android Advertising ID availability/zeros.
4. Network traffic tới vendor **trước và sau** user choice.
5. SDK auto-collection trong background, khi có push/deep link.
6. Data mapping: có IDFA/GAID, email hash, account ID, location hay report payload?
7. Event queue/retry sau khi revoke.
8. Behavior sau SDK upgrade, app update, reinstall, device policy change.
9. Quy tắc retention/deletion và purpose records.
10. No-identifiers fallback không làm hỏng feature chính.

**Lưu ý quan sát:** Có network request tới vendor **không tự chứng minh** nó là tracking; phải đánh giá payload, recipient, purpose, liên kết và chính sách. Ngược lại, không thấy một request trong vài phút cũng **chưa chứng minh** SDK không bao giờ thu thập.

### 33.1. Dùng test harness an toàn

- Có máy thử Android hỗ trợ Google Play services và máy không có provider khi cần.
- Có iPhone/iPad thật để kiểm tra ATT; Simulator có thể trả IDFA toàn số 0.
- Ghi **loại trạng thái và kết quả**, không ghi raw advertising IDs, token, email hoặc report data.
- Với network test, ẩn danh/giới hạn truy cập artifact; không đưa payload định danh thật vào báo cáo.
- Dùng test accounts và SDK sandbox/test mode chính thức khi có.

## 34. Ma trận 52 ca kiểm thử

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ADS01** | App không có mục đích marketing cần ID | Không đọc IDFA/AAID |
| **ADS02** | Chỉ cần quảng cáo theo ngữ cảnh | Không tự yêu cầu cross-app tracking |
| **ADS03** | Chỉ cần campaign-level attribution trên iOS | Xem xét AdAttributionKit, không bắt buộc IDFA |
| **ADS04** | iOS ATT `.notDetermined` | Giải thích mục đích, chỉ request khi phù hợp |
| **ADS05** | iOS ATT `.authorized` | Vẫn kiểm tra purpose/vendor policy |
| **ADS06** | iOS ATT `.denied` | Không tracking, không IDFA fallback |
| **ADS07** | iOS ATT `.restricted` | Không theo dõi, không ép mở Settings |
| **ADS08** | iOS request ATT nhưng OS không hiện prompt | Dựa vào status, không tự đánh dấu authorized |
| **ADS09** | iOS IDFA toàn số 0 | Không coi là user identifier hợp lệ |
| **ADS10** | iOS ATT granted rồi revoked khi app ở nền | Re-evaluate, stop collection khi resume |
| **ADS11** | iOS Simulator không có IDFA thật | Fallback đúng, không suy app bug |
| **ADS12** | iOS thiếu `NSUserTrackingUsageDescription` khi cần ATT | Preflight/release check phát hiện |
| **ADS13** | iOS có purpose string nhưng chưa grant | Không đọc IDFA theo assumption |
| **ADS14** | iOS dùng SDK deep-linking thực hiện cross-company tracking | Bao gồm trong ATT audit |
| **ADS15** | iOS SDK SSO có bên thứ ba tracking | Không bỏ qua trách nhiệm app |
| **ADS16** | iOS vendor dùng fingerprint | Chặn tích hợp, không coi ATT là ngoại lệ cho fingerprint |
| **ADS17** | iOS privacy manifest không khớp SDK behavior | Release gate fail |
| **ADS18** | iOS required reason API bị dùng để nhận diện thiết bị | Phát hiện và chặn |
| **ADS19** | iOS AdAttributionKit khi ATT denied | Đo attribution theo khả năng API không tracking |
| **ADS20** | iOS ATT permission state thay đổi giữa hai scene | Không áp result cũ vào policy mới |
| **ADS21** | Android target 33+ dùng GAID mà thiếu AD_ID | ID không khả dụng/zeros, không crash |
| **ADS22** | Android ad SDK tự merge `AD_ID` | Phát hiện qua merged manifest |
| **ADS23** | App Android không cần Advertising ID nhưng dependency khai báo | Xem xét loại quyền/SDK |
| **ADS24** | Android `AD_ID` là normal permission | Không hiện runtime permission dialog |
| **ADS25** | Android Advertising ID available | Chỉ dùng theo purpose policy |
| **ADS26** | Android Advertising ID đã bị xóa | API zeros, fallback không theo dõi |
| **ADS27** | Android user reset GAID | Không nối ID cũ và mới trái ý định |
| **ADS28** | Android limit ad tracking flag active | Không tạo profile cá nhân hóa |
| **ADS29** | Android Google Play services unavailable | App chính hoạt động, no ID fallback |
| **ADS30** | Android gọi AdvertisingIdClient trên main thread | Kiểm tra và chuyển sang IO dispatcher |
| **ADS31** | Android AD_ID có nhưng consent marketing denied | Không đọc/gửi ID cho mục đích đã từ chối |
| **ADS32** | Android Privacy Sandbox old API được đề xuất | Phát hiện deprecated, review lại roadmap |
| **ADS33** | Developer dùng `ANDROID_ID` thay GAID bị xóa | Security/privacy review fail |
| **ADS34** | Developer dùng email hash thay IDFA denied | Privacy review fail |
| **ADS35** | SDK auto-send khi `initialize()` | Phải trì hoãn/disable đúng lúc |
| **ADS36** | SDK analytics chỉ thu khi `logEvent()` nhưng app init trước consent | Kiểm chứng thật, không đoán |
| **ADS37** | SDK được cấu hình nonpersonalized | Kiểm tra gói tin và purpose thực |
| **ADS38** | Vendor cập nhật SDK làm thay data schema | Re-audit manifest/data mapping |
| **ADS39** | Remote flag bật tracking nhưng user đã denied | Gate vẫn chặn |
| **ADS40** | Offline event queue đang chờ thì user revoke | Cancel/purge theo policy, không replay |
| **ADS41** | Request đã gửi trước revoke | Xem data retention/withdrawal phía server/vendor |
| **ADS42** | Event chứa report title, vị trí hoặc ảnh | Chặn khỏi ad SDK |
| **ADS43** | Account A logout rồi B login | Queue A không ghi thành event nhận dạng B |
| **ADS44** | User choices khác nhau giữa hai accounts | Scope theo đúng policy, không copy mặc định |
| **ADS45** | ATT authorized nhưng một purpose consent khác denied | Không dùng dữ liệu cho purpose bị từ chối |
| **ADS46** | App reinstall hoặc backup/restore | Không tái tạo profile để vượt opt-out |
| **ADS47** | Người dùng chỉ đồng ý analytics nội bộ | Không tự bật personalized ads |
| **ADS48** | Người dùng chọn Decline trên pre-prompt | Không ép hiện ATT để dụ thay lựa chọn |
| **ADS49** | TalkBack/VoiceOver đọc màn hình privacy | Các lựa chọn rõ ràng và truy cập được |
| **ADS50** | Dashboard marketing có IDFA/GAID raw trong log | Phát hiện và loại |
| **ADS51** | Store privacy declaration không khớp reality | Không phát hành trước khi sửa |
| **ADS52** | Tính năng chính FieldReports khi tracking denied | Login, offline draft, sync và report vẫn hoạt động |

### 34.1. Cách chia tầng kiểm thử

**Unit tests:** policy gate, purpose decisions, denied/unknown, SDK state reducer, event allowlist.

**Integration tests:** SDK initialization, queue cancellation, account switch, vendor adapter và backend deletion workflow.

**Device tests:** iOS ATT qua Settings/authorization, Android GAID reset/delete, OS/target variations và Google Play services availability.

**Release tests:** Android merged manifest, Apple privacy manifests/signatures, App Privacy, Play Data safety, network egress và third-party SDK inventory.

**Không tự điền PASS dựa trên tài liệu SDK.** Test chỉ PASS khi quan sát được hành vi tương ứng trong cấu hình đang phát hành.

## 35. Case study: FieldReports muốn đo hiệu quả quảng cáo

### 35.1. Dữ kiện

FieldReports là ứng dụng nghiệp vụ. Nhóm marketing muốn biết chiến dịch nào thu hút người dùng. Product đưa ba đề xuất:

- **Phương án A:** Chỉ nhận số liệu campaign-level, không cần nhận dạng mỗi người dùng.
- **Phương án B:** Cung cấp quảng cáo theo ngữ cảnh trên một màn hình tùy chọn.
- **Phương án C:** Remarketing tới người dùng trên ứng dụng của công ty khác bằng cách liên kết dữ liệu.

App có:

- Access/refresh token;
- Report ID và nội dung công trình;
- Ảnh có thể chứa vị trí;
- Outbox offline;
- Nhiều tài khoản trên cùng thiết bị.

### 35.2. Một thiết kế sai

~~~text
onAppLaunch:
    initializeAllAdSDKs()
    rawId = readIDFAorGAID()
    sdk.setUserId(emailSha256)
    sdk.setProperties(allSessionAndReportFields)
    sdk.track("AppOpen")

if ID unavailable:
    rawId = fingerprintDevice()

onUserLogout:
    sdk.track("Logout")
    keepLastUserId()

onUserRevoke:
    doNothingUntilNextAppUpdate()
~~~

Sai vì tự thu trước lựa chọn, lẫn dữ liệu nghiệp vụ với ad data, fingerprint bypass, cross-account linking và không xử lý revocation.

### 35.3. Phương án thiết kế theo mức cần thiết

| Phương án | Khuyến nghị ban đầu | Điều kiện cần kiểm tra |
| --- | --- | --- |
| **A. Campaign-level** | Ưu tiên phương pháp privacy-preserving | AdAttributionKit trên Apple; vendor aggregate reporting có contract |
| **B. Contextual ads** | Có thể nếu sản phẩm thật sự cần | Vendor network requests, disclosures, không personal profiling khi denied |
| **C. Cross-company remarketing** | Chỉ cân nhắc sau privacy/legal/SDK review đầy đủ | Apple ATT khi thuộc tracking, Android user controls, purpose-specific consent và policy áp dụng |

**Không bắt buộc chọn C** chỉ vì vendor SDK hỗ trợ.

### 35.4. Sơ đồ kiến trúc

~~~mermaid
flowchart TD
    VIEW["FieldReports UI"] --> CORE["Core reports + offline sync"]
    VIEW --> PREF["Privacy preferences"]
    PREF --> GATE["Purpose / platform / vendor gate"]
    GATE --> PLAN{"Measurement strategy?"}
    PLAN -- "Aggregated" --> AGG["Privacy-preserving attribution"]
    PLAN -- "Contextual" --> CONTEXT["Contextual ad adapter"]
    PLAN -- "Tracking authorized" --> SDK["Approved ad SDK"]
    PLAN -- "Denied/unknown" --> NONE["No identifier collection"]
    CORE --> BACKEND["Backend AuthN/AuthZ for reports"]
    SDK --> VENDOR["Approved vendor, allowed data fields"]
    NONE --> CORE
    Note1["Report content, tokens, photo/location never sent by default"] -.-> SDK
~~~

### 35.5. Yêu cầu nghiệm thu

- Feature chính chạy bình thường khi denied.
- Không thu IDFA/GAID khi không đủ điều kiện.
- Không dùng alternative ID để lách denied/reset.
- Không truyền report/photo/token vào vendor.
- SDK không gửi tracking trước khi privacy gate cho phép.
- Có cập nhật khi user đổi tracking settings.
- Event queue không phát lại tracking sau revocation.
- Merged manifest và privacy declarations khớp runtime.
- AdAttributionKit/aggregate không bị nhầm với identifier-based tracking.
- User A và B không bị nối dữ liệu qua SDK ngoài chính sách.

## 36. Bài tập thực hành

### 36.1. Đề bài

Bạn là nhóm Android/iOS của FieldReports. Nhóm kinh doanh muốn đo hiệu quả cài đặt từ chiến dịch và có thể cân nhắc quảng cáo cá nhân hóa trong tương lai. Yêu cầu:

- App vẫn dùng bình thường khi user không cho tracking.
- Có một SDK measurement của bên thứ ba; SDK có thể tự gửi event khi khởi tạo.
- Một thiết bị có thể đổi giữa tài khoản A và B.
- Có bản nháp offline, ảnh, vị trí và backend AuthN/AuthZ.
- Người dùng có thể reset/xóa Android Advertising ID hoặc đổi ATT trong Settings.
- App cần phát hành trên Google Play và App Store.
- Không dùng fingerprint hoặc ID khác để vượt opt-out.

Thiết kế cũ:

~~~text
Android:
    manifest có AD_ID nhờ dependency
    app gọi AdvertisingIdClient trên main thread
    nếu zeros thì dùng ANDROID_ID
    không kiểm tra user purpose preference

iOS:
    đã có NSUserTrackingUsageDescription
    app tin có permission và đọc IDFA ngay
    nếu IDFA zeros thì dùng IDFV/email hash

Both:
    SDK initialize trước privacy decision
    tất cả report fields được gửi vào analytics adapter
    event queue vẫn upload sau revoke
    App Privacy / Play Data safety chưa kiểm chứng
~~~

### 36.2. Nhiệm vụ

1. Phân biệt IDFA, GAID/AAID, IDFV, ANDROID_ID, FID, account ID và App Set ID.
2. Giải thích vì sao **Android `AD_ID` normal** khác **Apple ATT authorization**.
3. Nêu ít nhất **15 sai lầm** trong thiết kế cũ, phân nhóm theo permission, tracking, SDK và data protection.
4. Quyết định cho phương án campaign-level, contextual ads và cross-app remarketing.
5. Thiết kế **purpose-specific privacy gate** với trạng thái denied/unknown.
6. Viết Swift sử dụng `ATTrackingManager` có xử lý `.denied`, `.restricted`, `.notDetermined`, `.authorized`.
7. Viết Kotlin lấy Advertising ID ngoài main thread và từ chối all-zero/opt-out.
8. Giải thích vì sao ATT authorized vẫn không tự cho phép mọi use case.
9. Giải thích vì sao không được dùng email hash, IDFV hay Android ID để lách.
10. Thiết kế lifecycle SDK từ `DISABLED` → `ALLOWED` → `REVOKED`, có queue policy.
11. Lập **SDK inventory** và sơ đồ data flow tới vendor.
12. Đề xuất cách kiểm tra requests tự phát khi SDK `initialize()`.
13. Phân tích logout A/login B và attribution queue.
14. Phân tích consent revocation khi thiết bị offline.
15. Kiểm tra Google Play merged manifest và App Store privacy manifests.
16. Giải thích trạng thái deprecated của Privacy Sandbox Android theo tài liệu hiện hành.
17. Chọn ít nhất **20 ca** trong ADS01–ADS52 để tạo test plan, gồm iOS/Android/SDK/network/privacy.
18. Đặt release gate, UX không ép buộc và log tối thiểu.

### 36.3. Mẫu kết quả

~~~text
A. Bảng nhu cầu và mục đích
   - Mục tiêu sản phẩm
   - Có cần identifier cấp cá nhân không?
   - Nền tảng / tín hiệu OS
   - Lựa chọn user
   - SDK/data flow
   - Fallback không tracking

B. Sơ đồ
   - Privacy gate trước SDK initialization
   - Event routing + revocation
   - Core business tách khỏi marketing

C. Test
   - Test ID, expected result, actual result, verdict
   - Không log identifier, token, report payload

D. Quyết định phát hành
   - SDK inventory
   - App Privacy / Data safety
   - Privacy/security sign-off
~~~

### 36.4. Tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự hoàn thành</summary>

**Apple:** Tracking theo định nghĩa Apple cần ATT; `NSUserTrackingUsageDescription` chỉ là purpose string, không tự grant; `.denied`/`.restricted` không tracking; IDFA có thể là UUID zeros; AdAttributionKit có thể đo campaign-level mà không cần prompt ATT nếu không thực hiện tracking khác.

**Android:** Google Play services Advertising ID có reset/delete/zeros; target Android 13+ dùng AD_ID normal permission; không có runtime prompt tương đương ATT chỉ vì AD_ID. Không dùng ANDROID_ID/fingerprint để bridge reset.

**SDK:** Đánh giá initialization auto-send và third-party sharing; nếu không đủ điều kiện, không initialize hoặc dùng mode được vendor chứng minh không tracking; dừng/purge queue sau revoke.

**Data:** Chỉ gửi event fields đã approve; tuyệt đối không tự gửi report text, ảnh, vị trí, token, account ID tới ad SDK.

**Testing:** Phủ denied/authorized/restricted, reset/delete, vendor init, purpose choices, offline queue, account switch, network egress và store declarations.

</details>

## 37. Checklist phát hành

- [ ] Có mô tả rõ nhu cầu quảng cáo/measurement và lý do cần định danh.
- [ ] Đã xét phương án không cần ID cấp user/device.
- [ ] Phân biệt IDFA, GAID/AAID, IDFV, App Set ID và account ID.
- [ ] Không dùng Advertising ID làm khóa báo cáo, mã định danh tài khoản hay key dữ liệu.
- [ ] Nếu iOS tracking theo chính sách, có ATT flow và purpose string đúng.
- [ ] Xử lý đầy đủ `.notDetermined`, `.authorized`, `.denied`, `.restricted`.
- [ ] Không đọc/gửi IDFA để tracking trước quyền cần thiết.
- [ ] Không lặp ATT prompt hoặc ép người dùng đồng ý.
- [ ] Có đường dùng tính năng cốt lõi khi từ chối tracking.
- [ ] Android target 33+ dùng AAID thì có `AD_ID` theo contract.
- [ ] Xác minh merged manifest, không chỉ app manifest.
- [ ] Không tưởng `AD_ID` là runtime consent dialog.
- [ ] Xử lý GAID zeros, reset/delete, opt-out và provider unavailable.
- [ ] Không đọc AdvertisingIdClient trên main thread.
- [ ] Không dùng ANDROID_ID/IDFV/email hash/fingerprint để vượt lựa chọn.
- [ ] Privacy Sandbox Android được nhận diện deprecated, không dùng tài liệu cũ như roadmap mặc định.
- [ ] Chỉ dùng AdAttributionKit/aggregate APIs theo use case và giới hạn của chúng.
- [ ] ATT authorization và purpose consent được quản lý như các tín hiệu riêng.
- [ ] Mục đích analytics, personalized ads, measurement có choices riêng nếu cần.
- [ ] Vendor/SDK inventory đầy đủ, có data fields, auto-collection và recipients.
- [ ] Không khởi tạo SDK thu tracking trước privacy gate.
- [ ] Có API stop/reset/purge hoặc chính sách không initialize tương ứng.
- [ ] Remote config không vượt denied/opt-out.
- [ ] Event adapter có allowlist, không gửi raw session/report.
- [ ] Không log IDFA/GAID, email hash, account token hoặc raw payload.
- [ ] Khi user revoke, dừng thu thập và xử lý queued events.
- [ ] Có quy trình xử lý dữ liệu đã gửi cho vendor theo retention/withdrawal.
- [ ] Privacy choices có scope và version được xác định.
- [ ] Account A/B không bị trộn tracking events trái mục đích.
- [ ] Tác vụ nền kiểm tra lại policy trước gửi.
- [ ] App Privacy Details và privacy manifests khớp hành vi thật.
- [ ] Apple required reason APIs và third-party SDK signatures được kiểm tra.
- [ ] Play Advertising ID declaration và Data safety khớp merged manifest/runtime.
- [ ] Có network egress tests trước/sau user consent.
- [ ] Có test tracking denied khi SDK khởi tạo.
- [ ] Có test all-zero IDs, SDK unavailable và opt-out reset.
- [ ] Có test ATT revoke/Android ID deletion qua Settings.
- [ ] Có test worker queue sau consent revoke và app relaunch.
- [ ] Có test accessibility và ngôn ngữ UI không ép buộc.
- [ ] Có test core functionality không phụ thuộc tracking.
- [ ] Có review luật/chính sách theo khu vực và loại sản phẩm liên quan.
- [ ] Release gate chặn SDK không kiểm soát dữ liệu và mọi cơ chế fingerprint bypass.

## Tài liệu tham khảo

Tài liệu dưới đây được đối chiếu theo các hướng dẫn chính thức hiện hành tháng 12/2026. Khi triển khai sản phẩm, xác minh lại phiên bản SDK/OS, khu vực phân phối và chính sách của từng store/vender.

1. [Apple — App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency).
2. [Apple — ATTrackingManager](https://developer.apple.com/documentation/apptrackingtransparency/attrackingmanager).
3. [Apple — ATT AuthorizationStatus](https://developer.apple.com/documentation/apptrackingtransparency/attrackingmanager/authorizationstatus).
4. [Apple — NSUserTrackingUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nsusertrackingusagedescription).
5. [Apple — AdSupport](https://developer.apple.com/documentation/adsupport).
6. [Apple — ASIdentifierManager advertisingIdentifier](https://developer.apple.com/documentation/adsupport/asidentifiermanager/advertisingidentifier).
7. [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/).
8. [Apple — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/).
9. [Apple — Ad Attribution](https://developer.apple.com/app-store/ad-attribution/).
10. [Apple — AdAttributionKit](https://developer.apple.com/documentation/adattributionkit).
11. [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files).
12. [Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/).
13. [Apple — Required-reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api).
14. [Apple — App Tracking Transparency in App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/).
15. [Android Developers — Best practices for unique identifiers](https://developer.android.com/identity/user-data-ids).
16. [Android Developers — Android 13 behavior changes (AD_ID)](https://developer.android.com/about/versions/13/behavior-changes-13).
17. [Google Play services — AdvertisingIdClient](https://developers.google.com/android/reference/com/google/android/gms/ads/identifier/AdvertisingIdClient).
18. [Google Play services — AdvertisingIdClient.Info](https://developers.google.com/android/reference/com/google/android/gms/ads/identifier/AdvertisingIdClient.Info).
19. [Google Play Console — Advertising ID policy and behavior](https://support.google.com/googleplay/android-developer/answer/6048248).
20. [Google Play Console — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469).
21. [Android Developers — Manifest merger](https://developer.android.com/build/manage-manifests).
22. [Google — Privacy Sandbox on Android (deprecated)](https://developers.google.com/admob/android/privacy/sandbox).
23. [Privacy Sandbox — Feature status](https://privacysandbox.google.com/overview/status).
24. [Google Play Console — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311).
25. [OWASP MASVS — Privacy](https://mas.owasp.org/MASVS/08-MASVS-PRIVACY/).
26. [OWASP MASTG — Privacy testing](https://mas.owasp.org/MASTG/).
27. [Google — Play Integrity API](https://developer.android.com/google/play/integrity).
28. [Apple — App Attest](https://developer.apple.com/documentation/devicecheck/establishing-your-app-s-integrity).
29. [Android Developers — App Set ID](https://developer.android.com/identity/user-data-ids#app-set-id).
30. [Apple — Vendor identifier (IDFV)](https://developer.apple.com/documentation/uikit/uidevice/identifierforvendor).

**Ghi nhớ:** **Định danh quảng cáo không phải điều kiện để ứng dụng hoạt động.** Khi thực sự cần tracking, phải hiểu **mục đích, phạm vi dữ liệu, cổng OS, lựa chọn người dùng, SDK bên thứ ba và chính sách phát hành**. Trên Apple, ATT xử lý tracking theo định nghĩa nền tảng, không chỉ IDFA; trên Android, `AD_ID` là normal permission cho Google Play services Advertising ID trong các cấu hình áp dụng, **không phải consent prompt**. Người dùng từ chối, xóa/reset ID hoặc thu hồi permission thì **không lấy identifier khác để lách**. Ưu tiên measurement ít xâm phạm, kiểm tra SDK trước khởi tạo, cô lập dữ liệu nghiệp vụ và giữ hành vi riêng tư đúng qua offline, foreground/background và thay đổi tài khoản.
