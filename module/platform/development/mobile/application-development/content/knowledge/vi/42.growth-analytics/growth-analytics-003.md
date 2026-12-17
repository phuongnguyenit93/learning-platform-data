# Áp dụng consent và trạng thái cho phép theo dõi trước khi khởi tạo SDK hoặc thu thập định danh phục vụ attribution

## 1. Vì sao consent phải được kiểm trước điểm khởi tạo SDK?

Trong ứng dụng di động, một thư viện attribution hoặc analytics có thể được cấu hình ngay lúc process khởi động, đăng ký lifecycle callback, tạo app-instance identifier, đọc Advertising ID hoặc tự tải dữ liệu về máy chủ trước khi người dùng nhìn thấy màn **Quyền riêng tư**. Nếu app chỉ hiện dialog sau khi SDK đã gửi first-open event thì việc người dùng chọn **Từ chối** không thể đảo ngược dữ liệu đã gửi. Một cờ `trackingEnabled=false` trong UI cũng không kiểm soát được SDK thứ ba đang auto-init trong `ContentProvider` hoặc `AppDelegate`.

Bài **“Áp dụng consent và trạng thái cho phép theo dõi trước khi khởi tạo SDK hoặc thu thập định danh phục vụ attribution”** thuộc chương **“Đo tăng trưởng di động”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module đào tạo thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc, lifecycle, quyền truy cập, offline storage và background tasks, đồng thời lựa chọn đa nền tảng khi hợp lý. Trọng tâm bài này là **consent-first attribution**, không phải tìm cách đạt nhiều lượt opt-in hơn bằng giao diện gây hiểu nhầm.

### 1.1. Kết quả người học cần đạt

1. Phân biệt **business/purpose consent**, **iOS App Tracking Transparency (ATT)**, **Android Advertising ID/AD_ID**, CMP/Google **UMP**, và các legal bases khác.
2. Xác định **tracking** theo chính sách Apple (liên kết dữ liệu qua ứng dụng/trang web của **công ty khác** cho quảng cáo/đo hiệu quả; hoặc chia sẻ cho data broker), khác với analytics nội bộ không có tracking xuyên công ty.
3. Viết **ma trận mục đích → dữ liệu → SDK → điều kiện bật**; hiểu người dùng có thể chọn analytics nhưng từ chối advertising.
4. Tạo cấu hình **disabled/denied by default ngay từ packaging**, không chỉ gọi một API sau khi SDK chạy.
5. Thiết kế **startup barrier**: consent storage/policy version/subject/ATT/UMP được xác minh trước khi SDK tùy chọn, identifier và tracking event hoạt động.
6. Xử lý `notDetermined`, `denied`, `restricted`, `authorized` của ATT; không biến quyền ATT thành consent GDPR hoặc ngược lại.
7. Xử lý Android Advertising ID API33 `AD_ID`, GAID reset/zero, UMP `canRequestAds` và Google Consent Mode v2.
8. Bảo đảm **rút consent, logout, switch tài khoản, process death, cold start và update app** không làm SDK tiếp tục gửi sự kiện không được phép.
9. Đo attribution có sai lệch denominator khi consent bị từ chối; ưu tiên aggregated/privacy-preserving measurement hơn fingerprinting.
10. Thiết kế unit/network/device tests và cổng phát hành **NO_GO** khi có leak định danh trước consent.

### 1.2. Quy tắc trung tâm

> Một kênh attribution có thể chạy **chỉ khi mọi điều kiện áp dụng với đúng mục đích, đúng người, đúng thời điểm đều hợp lệ**; thiếu bằng chứng được xử lý theo **fail-closed**. Nếu user không đồng ý, app vẫn phải cung cấp chức năng cốt lõi không phụ thuộc tracking khi có thể.

**Chú ý về pháp lý:** GDPR/ePrivacy và luật tại từng thị trường có thể dùng căn cứ pháp lý khác nhau cho từng xử lý dữ liệu. Mẫu trong bài **chọn consent làm điều kiện của các SDK analytics/marketing tùy chọn**, không khẳng định mọi diagnostic/security request hoặc mọi analytics ở mọi quốc gia đều luôn phải có cùng một opt-in. Cần người phụ trách pháp lý/privacy review cho sản phẩm thật. Quy định của App Store/Google Play là lớp **bổ sung** so với luật dữ liệu.

## 2. Fixture Delivery: người dùng, dữ liệu và mục tiêu tăng trưởng

**Delivery** là app giao hàng giả định chạy Android và iOS. Những dữ liệu sau là **fixture học tập**, không phải records thật hoặc chiến dịch đã triển khai.

| Thành phần | Giá trị giả định |
| --- | --- |
| Product | Delivery iOS/Android, app giao nhận ngoại tuyến |
| Tài khoản A | `account=A`, tenant `org-1`, order73 |
| Tài khoản B | `account=B`, tenant `org-2`, order91; B không có quyền order73 |
| Dữ liệu tác nghiệp | `proof-73` 18 MiB của A, operation `op-73`; server receipt `BB-73` |
| Event product | `proof_saved_locally`, `upload_receipt_confirmed`, `app_open` |
| Event marketing | `install_attributed`, `campaign_click`, `ad_conversion` |
| Data policy version | `privacy-v3` (fixture), thay khi mục đích thay đổi đáng kể |
| SDK nhánh analytics | `OptionalAnalyticsSDK` (cổng trừu tượng), Firebase Analytics nếu được duyệt |
| SDK nhánh attribution | `OptionalAttributionSDK` (cổng trừu tượng), ví dụ SDK MMP được thẩm định |
| Consent mục đích | `analytics`, `ad_attribution`, `ad_personalization` |
| iOS ATT | `notDetermined/authorized/denied/restricted` |
| Android GAID | Có thể bị reset/zero/không có Play services |
| Server | API vận hành phục vụ đơn hàng **khác** collector tùy chọn |
| Dữ liệu thực hành | Hoàn toàn synthetic; số lượt sample để luyện phép tính |

Không có `PRACTICE_CONTEXT` từ Prime. Mọi bài tập sẽ nêu đủ dữ liệu độc lập ngay trong bài, không trộn số liệu giữa các nhánh.

### 2.1. Các bất biến nghiệp vụ luôn phải giữ

- User không consent analytics vẫn **lưu chứng từ offline** được, không bị mất `proof-73` vì SDK tracking chưa chạy.
- User từ chối advertising vẫn **đăng nhập, xem đơn và gửi proof** theo authorization.
- Nếu server đã commit `op-73` và ACK mất, client retry **cùng operation ID**, server chỉ có **một `BB-73`** authoritative receipt.
- B không được xem ảnh/order73 của A; backend B token `GET /orders/73` vẫn **403**, bất kể tracking consent của hai người.
- Không gửi `proof-73`, bearer token, địa chỉ chi tiết, GPS thô hoặc tenant-level order ID vào marketing SDK để “tăng chất lượng attribution”.
- Consent của A không tự được thừa kế sang B trên shared device; data attribution đã queue của A không được tự ghép với tài khoản B.

### 2.2. Một timeline cần chặn

~~~text
t0: Cold start Delivery; no persisted consent for this account.
t1: A splash screen starts; third-party MMP SDK auto-inits.
t2: MMP reads advertising ID / assigns installation ID.
t3: MMP sends first-open to a vendor endpoint.
t4: App displays consent choices; user taps Deny.
Result: BAD — denial at t4 cannot undo t2/t3.

Correct:
t0: Packaged defaults block optional collection/auto-init.
t1: Load subject and privacy policy; hold SDK gate closed.
t2: Collect/apply per-purpose user choice; check OS ATT,
    UMP/legal conditions as relevant.
t3: Only allowed SDK/features initialized/configured,
    identifiers requested only where allowed.
t4: Consent revocation closes gate, stops optional writes,
    clears local queues, coordinates retention/deletion.
~~~

**“SDK đã link trong binary”**, **“SDK được init”**, **“SDK cho phép data collection”** và **“SDK thực sự gọi network”** là bốn sự kiện khác nhau; cần kiểm cả bốn. Một SDK có thể không gửi analytics events nhưng vẫn gọi endpoints khác. Không coi một Boolean `setConsent(denied)` là bằng chứng mọi network call đã bị ngăn.

## 3. Từ điển phải dùng chính xác: consent, permission, attribution và identity

| Thuật ngữ | Diễn giải | Điều không có nghĩa |
| --- | --- | --- |
| **Purpose consent** | Người dùng lựa chọn rõ ràng cho mục đích xác định, kèm version/time/proof | Không tự bao gồm mọi mục đích khác |
| **ATT authorization** | Trạng thái hệ điều hành iOS cho phép tracking theo định nghĩa Apple/IDFA | Không tự là consent GDPR hoặc đồng ý marketing email |
| **Android AD_ID** | Permission normal khi target API33+ để app dùng Google Play services Advertising ID | Không phải hộp thoại runtime đồng ý tracking |
| **GAID/AAID** | Google Advertising ID, có thể reset hoặc trả chuỗi zero | Không phải ID vĩnh viễn, không phải token auth |
| **IDFA** | Apple advertising identifier, cần ATT authorized để truy cập/tracking trên iOS14.5+ | Không phải `identifierForVendor` |
| **IDFV** | Identifier for Vendor, scope vendor | Không được dùng thay IDFA để theo dõi xuyên công ty khi ATT denied |
| **App instance ID** | ID do analytics SDK cấp cho một instance/app | Không mặc nhiên vô danh/ngoài luật privacy |
| **Attribution** | Liên hệ hoạt động quảng cáo với install/engagement/conversion | Không bắt buộc theo dõi cá nhân |
| **Fingerprinting** | Suy ra identity ổn định từ nhiều device/network signals | Không được thay cho ATT trên Apple dù hash dữ liệu |
| **CMP** | Consent Management Platform cho choices/disclosures | Không thay App Store/Play SDK policy hoặc Android permission |
| **UMP** | Google User Messaging Platform cho ads consent flow | `canRequestAds` không tự có nghĩa ATT authorized |
| **Consent Mode** | API thông báo các trạng thái xử lý dữ liệu cho Google SDK | Không tự tạo UI consent hoặc legal basis |
| **Privacy-preserving attribution** | Apple AdAttributionKit/SKAdNetwork hoặc tổng hợp theo cohort | Không cấp quyền đọc IDFA/GAID như personal ID |
| **Operational audit** | Log cần thiết để xác nhận đơn/receipt, bảo mật và hỗ trợ | Không được tái sử dụng marketing nếu thiếu cơ sở hợp lệ |

### 3.1. Giao điểm của hai câu hỏi

- **Được xử lý dữ liệu cho mục đích marketing này chưa?** → chính sách nội bộ + luật/privacy consent/legitimate basis áp dụng.
- **Được phép tracking theo chính sách iOS hoặc truy cập IDFA chưa?** → **ATT status = authorized** trên platform/flow liên quan.

**Cả hai điều kiện** phải thỏa khi một chiến dịch iOS sử dụng identity-level cross-company tracking. Một user bấm “Cho phép quảng cáo” trong UI nhưng chọn **Ask App Not to Track** trên ATT → **không** IDFA/cross-company tracking. Một user cấp ATT nhưng đã từ chối purpose ad attribution → vẫn **không** bật MMP identity-level tracking. <https://developer.apple.com/support/user-privacy-and-data-use/>.

## 4. Thiết kế consent hợp lệ và đủ hạt (granularity)

Trong sản phẩm thực, team privacy/legal xác định các purpose hợp lệ và cơ sở pháp lý theo vùng. Nếu chọn consent làm legal basis, GDPR Article 7 và guidance từ European Commission yêu cầu **tự nguyện, cụ thể, được thông tin đầy đủ, thể hiện bằng hành động tích cực và dễ rút lại**. Các hộp kiểm tick sẵn, “đóng modal là đồng ý”, “chấp nhận mọi tracking để mở ứng dụng” là những sai lầm phổ biến. [EU Commission: Valid consent](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/legal-grounds-processing-data_en).

### 4.1. Ma trận mục đích có thể độc lập

| Purpose | Data/event dự kiến | Recipient | Default policy của bài | Điều kiện bật |
| --- | --- | --- | --- | --- |
| `analytics` | Funnel aggregate, screen flow không PII | SDK analytics đã review | **DENIED/UNKNOWN** | Consent analytics valid, approved SDK + zero unauthorized collection |
| `ad_attribution` | Campaign ID/install conversion | MMP/ad network theo contract | **DENIED/UNKNOWN** | Consent ad attribution + ATT iOS nếu có tracking, platform policy |
| `ad_personalization` | Segment/remarketing signals | Ads vendor | **DENIED/UNKNOWN** | Consent riêng + ATT iOS nếu cross-company tracking + platform ad policy |
| `operational_fulfillment` | Order/proof/status ACK | Backend service cho chức năng | **Ngoài SDK marketing** | Auth/contract/legal basis riêng, minimum necessary |
| `security_fraud` | Abuse signals được phê duyệt | Backend security | **Ngoài marketing SDK** | Necessity/legal review, no reuse for ads |
| `diagnostics` | Crash reports/redacted metadata | Crash SDK đã review | Theo **privacy policy riêng** | Phân loại, cấu hình first-launch và legal basis phù hợp |

Nếu **diagnostics** hoặc crash SDK cũng thu identifiers/địa chỉ/IP và auto-sends trước consent, phải review riêng; không vì “crash” mà mặc nhiên miễn mọi disclosure.

### 4.2. Nội dung prompt rõ ràng

~~~text
Quyền riêng tư trong Delivery

Đo hiệu quả sử dụng [Tùy chọn, mặc định Tắt]
Giúp cải thiện các bước lưu và đồng bộ chứng từ.
Dữ liệu: sự kiện sử dụng đã tối thiểu hóa.
Bên nhận: nhà cung cấp phân tích được nêu trong chính sách.

Đo hiệu quả chiến dịch quảng cáo [Tùy chọn, mặc định Tắt]
Có thể dùng tín hiệu chiến dịch và định danh quảng cáo
nếu nền tảng cho phép để đo lượt cài đặt/chuyển đổi.
Chúng tôi không dùng ảnh chứng từ hoặc mã đơn hàng.

Cá nhân hóa quảng cáo [Tùy chọn, mặc định Tắt]
Dùng dữ liệu quảng cáo theo phạm vi đã công bố.

[Từ chối tùy chọn]    [Lưu các lựa chọn]
Xem đầy đủ chính sách | Thay đổi lựa chọn trong Cài đặt
~~~

Đây chỉ là copy mẫu. Không dùng UI deceptive (nút deny khó nhìn, button forced, text mơ hồ). Nếu dùng UMP/CMP vendor, phải theo message formats, region policy và quyền reopen privacy options. **Không yêu cầu ATT prompt nếu không có tracking theo định nghĩa Apple**.

## 5. Mô hình hai trục iOS: consent mục đích × ATT hệ điều hành

iOS14.5+ yêu cầu ATT permission trước khi app tracking người dùng hoặc truy cập IDFA theo quy định Apple. [Apple: AppTrackingTransparency](https://developer.apple.com/documentation/apptrackingtransparency) nêu bốn trạng thái:

- `notDetermined`: OS chưa có quyết định; **chưa** cho phép cross-company tracking, có thể xin prompt nếu app thực sự cần và thời điểm hợp lệ.
- `authorized`: OS cho phép tracking, **nhưng** vẫn cần consent/basis cho purpose, disclosure và các điều kiện khác.
- `denied`: OS không cho phép tracking; **không** truy cập IDFA hay thay bằng hashed email/IP fingerprint để theo dõi.
- `restricted`: OS hạn chế theo dõi; xem như **không được** theo dõi, không lách hạn chế.

### 5.1. Ma trận cho identity-level ad attribution

| Purpose consent `ad_attribution` | ATT | Phép đo được phép trong fixture |
| --- | --- | --- |
| Unknown | `notDetermined` | Không khởi tạo MMP identity collection, không đọc IDFA |
| Denied | `authorized` | Không identity attribution dù OS cho phép |
| Granted | `notDetermined` | Chưa tracking, có thể xin ATT theo policy nếu cần |
| Granted | `authorized` | Chỉ được dùng SDK/data đúng purpose/disclosure và vendor contract |
| Granted | `denied` | Không tracking/IDFA, chuyển privacy-preserving measurement nếu hợp lệ |
| Granted | `restricted` | Không tracking/IDFA |
| Revoked | bất kỳ | Ngăn gửi event/ID mới, stop SDK và xử lý queued data |
| Granted theo policy v2, app đã đổi purpose v3 | `authorized` | Cần đánh giá lại consent, **không tự nâng permission** |

### 5.2. ATT không thay thế consent của tổ chức

Apple FAQ nói rõ người dùng cấp phép website riêng nhưng **từ chối ATT trong app** thì không thể tracking dữ liệu được thu trong app với dữ liệu của công ty khác. IDFV, hashed phone/email hoặc device fingerprints không phải đường vòng. Apple cấm fingerprinting ngay cả khi ATT authorized vì bản chất tracking bằng device signals sai chính sách. <https://developer.apple.com/support/user-privacy-and-data-use/>.

### 5.3. Không ép permission để mở ứng dụng

Theo [Apple User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/), không được **gate app functionality hoặc thưởng/punish** để buộc user chọn Allow Tracking. Delivery phải hoạt động đăng nhập, lưu proof offline, sync when authorized và xem đơn mà không có attribution. Chỉ các tính năng marketing tùy chọn chịu ảnh hưởng consent.

## 6. Android: Advertising ID, permission AD_ID và quyền chọn của người dùng

Trên Android thiết bị có Google Play services, **Advertising ID/GAID** là định danh phục vụ quảng cáo có thể reset/xóa hoặc bị giới hạn. Android13 (API33) trở lên yêu cầu app **target API33+** dùng GAID phải khai `com.google.android.gms.permission.AD_ID` trong merged manifest; nếu thiếu, API có thể trả **chuỗi toàn số 0** thay cho identifier. Tuy vậy đây là **normal permission**, không phải một màn đồng ý marketing của người dùng. <https://developer.android.com/about/versions/13/behavior-changes-13>, <https://support.google.com/googleplay/android-developer/answer/6048248>.

### 6.1. Ba câu hỏi Android phải tách riêng

| Câu hỏi | Kiểm ở đâu? | Kết luận đúng |
| --- | --- | --- |
| App đã khai AD_ID trong final merged manifest chưa? | Manifest APK/AAB và dependencies | Có permission chỉ là điều kiện kỹ thuật |
| Người dùng/device có GAID khả dụng không? | Google Play services, reset/delete/opt-out behavior | Identifier có thể null/zero/change, không mã user vĩnh viễn |
| Sản phẩm **được phép xử lý** GAID cho purpose này chưa? | Consent/legal policy/CMP/Play Data Safety | Phải check **trước khi request** API/khởi tạo SDK cần ID |

Không phát sinh `GAID` qua IMEI, Android ID, MAC address, fingerprint hoặc hashed email để thay thế quảng cáo ID khi user chặn; Google Play có chính sách về persistent identifiers. Nếu SDK ads trong dependency tự **merge `AD_ID`**, app vẫn phải chịu trách nhiệm kê khai/đánh giá library manifest. Nếu **không cần** GAID, tránh khai/cấp quyền không cần thiết và audit dependencies.

### 6.2. Quyền AD_ID không là bằng chứng đồng ý

~~~xml
<!-- AndroidManifest.xml — chỉ khi ứng dụng thực sự dùng GAID
     và privacy/legal review kết luận cần quyền này. -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="com.google.android.gms.permission.AD_ID" />
    <application />
</manifest>
~~~

Đây là **trích đoạn manifest**, không phải manifest release hoàn chỉnh. Không thêm permission chỉ để “tăng attribution coverage”. Nếu app không dùng Advertising ID nhưng SDK AAR thêm permission vào merged manifest, cần thẩm định và có thể cấu hình dependency/manifest merger theo sản phẩm, **không sửa library ngoài scope mà không kiểm runtime**. [Google Play Advertising ID policy](https://support.google.com/googleplay/android-developer/answer/6048248).

### 6.3. Khi GAID không có

- Ads ID API trả all-zero hoặc không khả dụng: **không gửi giá trị zero như một user identifier** và không tự sinh stable alternative.
- User reset GAID: identifier cũ không được dùng để “nối lại người” nhằm vô hiệu hóa lựa chọn reset.
- Không có Google Play services (một số thiết bị/khu vực): attribution SDK phải degrade gracefully.
- Consent bị từ chối: không gọi API rồi kiểm “giá trị có zero không”; gate phải chặn việc đọc trước.
- Dữ liệu chuyển sang **aggregate/consented attribution** nếu mục đích cho phép, không tạo synthetic campaign attribution per-user khi không có tín hiệu.

## 7. Dữ liệu nào được thu trước consent? Phân loại trước khi gắn SDK

Bài này yêu cầu **không khởi tạo SDK analytics/attribution tùy chọn hoặc thu identifier tracking khi chưa có consent hợp lệ**, nhưng không cấm mọi traffic cần thiết để chạy sản phẩm. Một app vận chuyển vẫn cần xác thực, lấy cấu hình an toàn, lưu đơn và đồng bộ chứng từ có quyền.

### 7.1. Data flow map

~~~mermaid
flowchart TD
 A["App launch (no consent for optional telemetry)"]
 B["Load essential operational configuration"]
 C["Consent store and privacy version"]
 D{"Purpose/legal/OS/vendor gates valid?"}
 E["Operational API: auth/order/proof only"]
 F["Do not init optional identity SDK"]
 G["Initialize permitted analytics/MMP"]
 H["Optional events & permitted identifiers"]
 I["Privacy-preserving aggregated attribution"]
 A --> B --> E
 A --> C --> D
 D -->|No| F --> I
 D -->|Yes| G --> H
~~~

Bất kỳ SDK/mạng nào dùng để hiển thị consent banner cũng cần review data-minimization. **“Consent SDK” không tự miễn GDPR/Play privacy obligations**; nếu CMP gọi home với IP/device metadata trước khi người dùng đồng ý, legal/privacy team phải hiểu cơ sở xử lý và dữ liệu thực. Một OS service gọi endpoint bảo mật để chức năng hoạt động có thể có legal basis khác, **không được reuse identity** phục vụ marketing.

### 7.2. Dữ liệu nhạy cảm bị cấm lẫn vào attribution

| Trường | Có nên gửi MMP? | Lý do |
| --- | --- | --- |
| `campaign_id` opaque từ chiến dịch hợp lệ | Có điều kiện theo purpose/OS | Đo marketing nếu consent và contract cho phép |
| `install_event` aggregate | Có thể qua privacy-preserving flow | Cần xem granularity và re-identification |
| `session_id` liên kết user giữa apps | Không trước ATT/consent | Có thể là tracking identifier |
| `account_id=A`/`tenant=org-1` | Không theo fixture | Dữ liệu nghiệp vụ không cần cho attribution |
| `order_id=73` | Không | Có thể liên kết user/đơn hàng |
| `proof-73` bytes/ảnh/thumbnail | **Không** | Chứng từ nhạy cảm |
| `authorization: Bearer ...` | **Không bao giờ** | Secret và credential |
| GPS precise lat/long | Không theo fixture | Location sensitive, dễ re-identification |
| Hashed email/phone | Không dùng “ẩn danh hóa” mặc định | Hash vẫn có thể là identifier |
| `IDFA`/`GAID` | **Chỉ khi toàn bộ gate hợp lệ** | Dữ liệu quảng cáo có chính sách |
| `consent_state` là “DENIED” | Telemetry audit tối thiểu ở storage nội bộ | Không gửi denial kèm stable user ID cho SDK đang bị chặn |

### 7.3. “First-open event” không được miễn

Marketing gọi `first_open` là “sự kiện tăng trưởng quan trọng” không tạo quyền thu dữ liệu sớm. Khi user từ chối, nhóm chấp nhận measurement loss và chuyển sang các chỉ số khác có cơ sở pháp lý phù hợp, thay vì queue mọi pre-consent event rồi upload sau nếu user cuối cùng bấm Allow. Nếu sau này user đồng ý, mặc định bắt đầu thu **từ thời điểm cho phép**, không mặc định backfill lịch sử bị chặn.

## 8. Kiểm kê SDK: code app có thể an toàn nhưng dependency auto-init trước consent

Một nền tảng đa SDK có thể auto-init trước `Application.onCreate` hoặc `AppDelegate.application`:

- Android `ContentProvider` từ AAR được platform tạo **trước** callback `Application.onCreate`; thư viện có thể mở kết nối hoặc tạo ID.
- Android `Startup Initializer`/manifest auto-init, service providers, WorkManager startup, Ads/Crash/Analytics dependencies.
- iOS static framework `+load`, Swift/Obj-C initialization side effects, Firebase/third-party code config từ `AppDelegate`/SwiftUI lifecycle, extension targets.
- React Native/Flutter plugin wrappers có thể gọi native SDK sớm hơn Dart/JS consent screen.
- WebView pixel, in-app messaging, remote config/feature-flag SDK và ad mediation adapters có thể truyền data dù app chưa gọi `logEvent`.
- Extension/widget/share sheet có thể chạy **không có UI consent prompt** và dùng chung storage/SDK config sai.

### 8.1. Inventory bắt buộc

| SDK/chặng | Mục đích | Auto-init? | Identifier tạo/đọc? | Network trước consent? | Control và evidence |
| --- | --- | --- | --- | --- | --- |
| Authentication client | Essential login | Có thể | Scoped token user | Có cơ sở nghiệp vụ | API audit, không sharing marketing |
| Firebase Analytics | Optional analytics | Có thể qua Firebase bootstrap | App instance ID, event properties | Cần kiểm phiên bản | Collection defaults disabled + consent API |
| MMP attribution | Optional ad measurement | Tùy SDK | IDFA/GAID/device signals | Cần kiểm vendor | Disable auto-init, gated start, request logs |
| Ads mediation SDK | Ads serving | Tùy library | GAID/IDFA nếu enabled | Có thể | UMP/ATT + control all adapters |
| Crash reporter | Diagnostics | Có thể | Installation/session ID | Có thể | Separate basis/consent + before-init config |
| CMP/UMP | Consent management | Có thể để cung cấp UI | Consent status, region signals | Có thể | Minimal collection + vendor review |
| Operational network client | Order/proof | Có | Backend auth token | Có (core function) | Do not send to ad/analytics collector |
| Location/camera | Essential only when user requests | On-demand | Permission/data | No marketing path | OS permission + purpose, no forwarding |
| Deep-link/attribution plugin | Campaign redirects | Có thể | Click ID/deferred link | Cần kiểm | Filter params + gated attribution forwarding |

### 8.2. Phép kiểm ba lớp

1. **Static inventory:** package locks, Podfile/SPM, Gradle dependency tree, merged manifest/providers, plist/privacy manifests, SDK list/third-party hosts.
2. **Runtime cold-launch:** fresh install/no consent, trace process startup/network requests/identifier API calls trước dialog; iOS device và Android physical nếu cần.
3. **Vendor contract audit:** tài liệu SDK về tắt auto-init, tracking, data retention, revoke/delete; nếu SDK không đáp ứng first-launch no-collection, **không khởi tạo/tích hợp path đó** khi chưa có cơ sở phù hợp, hoặc thay vendor.

**Đừng kết luận SDK không thu dữ liệu chỉ vì không thấy request trong một đoạn logcat ngắn.** Nó có thể queue disk, gửi khi có network, khi app background hoặc sau reboot; cần test window thời gian và endpoints đầy đủ.

## 9. Cold-start barrier: ngăn race condition trước khi SDK được cấp quyền

Ngay khi khởi động, ứng dụng phải biết **subject** (guest/A/B), policy version, purpose choice và OS status. Nhưng consent store có thể đọc bất đồng bộ, backend feature flags chưa về và Apple ATT prompt chưa xuất hiện. **Unknown = deny for optional collection**, tránh việc một async callback gọi `startSdk` sớm hơn UI/privacy state.

### 9.1. Trình tự khởi động đúng

~~~mermaid
flowchart TD
 S["Process cold start"]
 D["Packaged defaults: optional SDK collection OFF"]
 L["Load stored consent & subject in trusted store"]
 P["Validate policy version/expiry/purpose scope"]
 O["Read OS tracking permission (iOS ATT if relevant)"]
 U["Refresh CMP/UMP applicability when relevant"]
 G{"All purpose, OS, vendor, legal gates valid?"}
 X["Optional SDKs remain disabled, no IDFA/GAID reads"]
 Y["Initialize/enable only permitted SDK capabilities"]
 Z["Allow only events after ready epoch"]
 S --> D --> L --> P --> O --> U --> G
 G -->|No / error / unknown| X
 G -->|Yes| Y --> Z
~~~

### 9.2. Không kiểm soát được early SDK init thì chưa được GO

Một team có thể viết:

~~~kotlin
// Anti-pattern trên Android: đã quá muộn nếu SDK
// auto-init từ ContentProvider và gửi dữ liệu trước đây.
override fun onCreate() {
    super.onCreate()
    thirdPartyMmp.setTrackingEnabled(false)
}
~~~

Đây là **ví dụ phản diện**, không phải giải pháp. Tương tự trên iOS, đặt `Analytics.setAnalyticsCollectionEnabled(false)` sau `FirebaseApp.configure()` mà không đặt default-disabled trong `Info.plist` có thể để lại cửa sổ collect/startup. Một SDK đã viết cached install ID trước khi UI xuất hiện không biến ID đó thành hợp lệ khi app gọi disable muộn.

### 9.3. Gate tối thiểu theo trạng thái

- `UNKNOWN/LOADING`: không SDK tùy chọn, không IDFA/GAID, không upload event queue.
- `DENIED`: không SDK tùy chọn thuộc purpose đó; vẫn cho core operational work.
- `GRANTED` có policy version đúng và đủ điều kiện OS: bật **chỉ purpose phù hợp**.
- `ATT_DENIED/RESTRICTED`: không cross-company tracking/IDFA ngay cả khi app consent Granted.
- `REVOKING`: **cấm enqueue ngay**, stop SDK and cancel outgoing optional jobs; sau đó purge/retention workflow.
- `EXPIRED/NEW_PURPOSE`: quay về blocked/needs-choice, không dùng grant v2 cho purpose v3.
- `ACCOUNT_SWITCH`: increment epoch, stop optional SDK/user-bound identity, clear state cũ trước khi cho user mới dùng.

### 9.4. Race giữa callback và quyền bị rút

Nếu network/SDK callback A đến sau khi B login hoặc sau người dùng rút đồng ý, **không** được gửi sự kiện dựa trên một snapshot `granted` cũ. Mỗi event cần được validate ở **điểm enqueue và ngay trước send**, với privacy epoch/session owner. Các tác vụ upload `proof-73` của A ở tầng operational cần chính sách auth riêng; đừng cancel/lose outbox của user chỉ vì từ chối quảng cáo.

## 10. Lưu consent: subject, mục đích, chính sách và bằng chứng

Tối thiểu record consent trong sản phẩm phải chứa **purpose**, `granted/denied`, policy text version, thời điểm, scope user/guest và source UI/CMP. Đừng ghi vào marketing analytics SDK chính trạng thái `DENIED` kèm user ID để lưu audit; đó tự tạo một sự kiện thu data ngoài gate.

### 10.1. Schema đề xuất

~~~json
{
  "schemaVersion": 2,
  "subjectKey": "local-A-opaque",
  "policyVersion": "privacy-v3",
  "updatedAtUtc": "2026-12-15T08:00:00Z",
  "source": "delivery-privacy-center",
  "purposes": {
    "analytics": "granted",
    "ad_attribution": "denied",
    "ad_personalization": "denied"
  },
  "platform": {
    "os": "ios",
    "att": "denied",
    "lastCheckedAtUtc": "2026-12-15T08:00:00Z"
  },
  "audit": {
    "evidenceId": "opaque-consent-change-001",
    "noticeVersion": "notice-2026-12"
  }
}
~~~

**Record hoàn toàn giả lập.** Không mặc định IP/GPS, email/hash email, IDFA/GAID hoặc full event payload là cần thiết để chứng minh consent. Có thể dùng server-side audit có giới hạn quyền và retention, không biến local consent record thành tracking super-cookie.

### 10.2. Persistence và subject boundary

- Guest và signed-in A/B có thể có choices khác nhau. Trên shared device, không auto-attach consent A cho B.
- Không lấy session `account=A` làm marketing ID ổn định; dùng opaque identifiers có scope và purpose nếu thực sự cần.
- Khi user logout, xóa user identity khỏi SDK, stop/cancel events A, **không** xóa vận đơn/outbox A nếu chưa có safe reconciliation.
- Khi app update thay `privacy-v3` hoặc vendor/purpose, product/privacy quyết định có cần hỏi lại; **unknown purpose mặc định denied**.
- Khi settings OS ATT đổi ngoài app, đọc lại lúc resume trước khi tracking, không tin giá trị persisted cũ.
- Mất network khi lấy CMP state phải được xử lý theo policy. UMP có thể có cached valid state cho ads; ứng dụng có strict consent policy của riêng mình vẫn cần đối chiếu, **không tự suy allow từ cache cũ**.

## 11. iOS ATT: hỏi đúng thời điểm, đọc lại status và không lách qua fingerprint

**ATT không phải hộp thoại consent tùy biến.** Khi app muốn thực hiện tracking theo định nghĩa Apple hoặc truy cập IDFA, app phải dùng `AppTrackingTransparency.framework` và khai `NSUserTrackingUsageDescription` mô tả trung thực lý do. API `ATTrackingManager.requestTrackingAuthorization(completionHandler:)` trả về một trong bốn trạng thái; callback có thể tới bất đồng bộ, cần cập nhật UI trên main thread. <https://developer.apple.com/documentation/apptrackingtransparency>.

### 11.1. Trình tự khuyến nghị

1. Trước cả màn ATT: **chặn mọi SDK identity-level tracking**; load consent theo purpose có scope.
2. Giải thích rõ mục đích (nếu cần), không đánh lừa, không chặn tính năng core nếu không Allow.
3. Chỉ yêu cầu prompt ATT khi app **thực sự có tracking** cần được cấp quyền; tránh prompt không có mục đích và tránh lặp liên tục.
4. Trước khi gọi ATT, bảo đảm ứng dụng ở trạng thái UI có thể hiển thị system dialog phù hợp; đừng tự động gọi lúc app còn background.
5. Đọc `trackingAuthorizationStatus` sau callback và khi app foreground/resume nếu cần; user có thể đổi permission trong Settings.
6. Với `authorized`, **vẫn** kiểm purpose grant/region/vendor SDK; chỉ sau đó mới request IDFA và tracking events.
7. Với `notDetermined/denied/restricted`, không đọc IDFA hoặc thực hiện cross-company tracking; có thể dùng privacy-preserving APIs theo điều kiện.
8. Khi user từ chối, không hiện modal “Bạn phải bật tracking mới giao hàng được”. `Upload proof`/`order list` hoạt động tiếp.

### 11.2. Info.plist mô tả mục đích

~~~xml
<!-- Trích đoạn bên trong Info.plist <dict> -->
<key>NSUserTrackingUsageDescription</key>
<string>Cho phép đo hiệu quả chiến dịch quảng cáo để chúng tôi hiểu nguồn cài đặt ứng dụng. Bạn có thể từ chối và vẫn dùng các chức năng giao hàng.</string>
~~~

**Nội dung ví dụ** phải phù hợp với hoạt động thật, privacy notice, tracking domains và SDK. Không mô tả một thứ (“cải thiện app”) nhưng dùng IDFA cho remarketing cross-company. Nếu app không tracking, **không cần** tạo ATT prompt chỉ để thu một giá trị “cho phép” đưa vào KPI.

### 11.3. Anti-pattern phải loại

- App consent granted → gọi `ASIdentifierManager.advertisingIdentifier` **trước** ATT authorized.
- ATT denied → chuyển sang IDFV/hashed email/IP+user-agent làm identity marketing.
- ATT restricted → cứ prompt lại hoặc “mượn” system device fingerprint.
- Tự chọn “Allow” bằng pre-ticked checkbox không qua OS ATT.
- Xóa/hide chức năng giao nhận nếu user không allow tracking.
- Một MMP lib đọc IDFA trong static initializer trước `ATTrackingManager` callback.
- Chỉ lưu ATT status tại install đầu, không đọc lại sau user thay Setting.
- Gửi user/token/camera proof vào event để “phân biệt campaign conversion”.

**Theo Apple**, fingerprinting bị cấm, kể cả khi user cấp ATT. <https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api>, <https://developer.apple.com/support/user-privacy-and-data-use/>.

## 12. UMP/CMP: privacy options và quyền quảng cáo có workflow riêng

Google **User Messaging Platform (UMP)** hỗ trợ thu/thể hiện lựa chọn privacy cho Google Ads/AdMob/Ad Manager theo cấu hình message và thị trường. Với cả Android/iOS, hướng dẫn mới yêu cầu cập nhật consent information **mỗi lần app launch**, hiển thị form khi cần và kiểm `canRequestAds` **trước khi request ads**. [Android UMP](https://developers.google.com/admob/android/privacy), [iOS UMP](https://developers.google.com/admob/ios/privacy).

### 12.1. Ranh giới quan trọng

- **UMP consent status** có thể cho phép request ads ngay cả khi **CMP không cần hiển thị form** ở một vùng; không kết luận `canRequestAds=true` nghĩa user đã bấm “Accept all”.
- UMP có thể cho phép non-personalized ads theo các quy định liên quan; `canRequestAds` không đồng nghĩa `ad_personalization=granted` trong chính sách ứng dụng.
- Trên iOS, một ad SDK có tracking identity-level vẫn cần **ATT authorized** nếu thuộc định nghĩa Apple, **dù** UMP cho request ads.
- Nếu app sử dụng MMP cho attribution **không phải Google ads**, UMP không tự tạo contract/consent hợp lệ với MMP đó.
- SDK CMP có thể cần được load để thu consent, nhưng **nó cũng cần privacy review**; không coi mọi network request của CMP đều được miễn điều kiện pháp lý.
- User có thể **mở lại Privacy Options**, không ép họ phải xóa app để thay lựa chọn.
- UMP docs khuyên **không đọc một consent string cache do app tự lưu** thay cơ chế UMP đã được cập nhật; cached UMP state được SDK đánh giá theo flow hiện hành, còn internal policy của app phải kiểm riêng.

### 12.2. UMP Android: sơ đồ event

~~~text
App Activity is visible
  → Request UMP consent info update for current launch
  → Check if privacy form is required
  → Present form if required and wait for completion
  → Check consentInformation.canRequestAds()
  → Also verify app purpose, OS/vendor policy and ad SDK
  → Initialize/request only allowed ad features
  → Make privacy-options entry point available when required

Error fetching UMP:
  → do not assume default GRANTED.
  → SDK may allow requests based on valid previous consent;
    stricter app policy can remain CLOSED.
  → record redacted error, retry later, never bypass ATT.
~~~

### 12.3. Kotlin UMP trích đoạn API theo tài liệu

~~~kotlin
// Giản lược: Activity đã hiển thị, UMP dependency đã cấu hình.
// Đây không phải full initialization; version UMP cần pin.
val consentInfo = UserMessagingPlatform.getConsentInformation(this)
val params = ConsentRequestParameters.Builder().build()

consentInfo.requestConsentInfoUpdate(
    this,
    params,
    {
        UserMessagingPlatform.loadAndShowConsentFormIfRequired(
            this
        ) { formError ->
            // Kiểm formError và consentInfo.canRequestAds()
            // CÒN phải kiểm purpose/legal/OS ATT (nếu iOS)
            // và các điều kiện bắt buộc khác của sản phẩm.
            if (consentInfo.canRequestAds()) {
                // proceed only through separate app consent gate
            }
        }
    },
    { error ->
        // Do not convert error into blanket consent.
        // Present operational app without optional ads.
    }
)
~~~

Đoạn Kotlin minh họa API hiện hành dành cho UMP Android, các imports/Gradle dependencies không được đưa vào vì là **trích đoạn cần tích hợp theo SDK version**; không claim chạy độc lập. Có thể check `canRequestAds` ngay sau `requestConsentInfoUpdate` theo docs, **nhưng** luôn kiểm cả app gate và tránh request ads hai lần do callbacks cùng true.

## 13. Firebase Analytics/Google Consent Mode v2: bốn mục đích khác nhau

Theo [Google: Set up consent mode for apps](https://developers.google.com/tag-platform/security/guides/app-consent), các trạng thái liên quan app analytics/ad measurement bao gồm:

| Consent Mode v2 | Ý nghĩa theo Google SDK | App purpose cần đối chiếu |
| --- | --- | --- |
| `analytics_storage` | Storage/analytics identifiers và measurement | `analytics` |
| `ad_storage` | Advertising storage/identifiers | `ad_attribution`/ads purpose |
| `ad_user_data` | Cho phép dữ liệu user phục vụ Google advertising | Policy riêng, **không** tự suy từ analytics |
| `ad_personalization` | Cá nhân hóa quảng cáo | `ad_personalization` |

Trạng thái `granted/denied` do app gửi **không thể biến một purpose grant thành tất cả grants**. Dữ liệu gửi đi còn chịu Google SDK configuration, applicable regional policies và consent/basis. Consent Mode có cơ chế measurement trong trường hợp denied tùy setup; nếu yêu cầu **tuyệt đối không phát requests/identifiers trước consent**, cần **chặn SDK collection/loading** và đo network, không chỉ đổi các consent bits rồi giả mọi packets ngừng.

### 13.1. Kotlin API mẫu cho trạng thái denied và granted

~~~kotlin
// Ví dụ dùng Kotlin extensions theo phiên bản Firebase tương thích.
// Không import hoặc gọi khi SDK chưa được gating/configured.
Firebase.analytics.setConsent {
    analyticsStorage(ConsentStatus.DENIED)
    adStorage(ConsentStatus.DENIED)
    adUserData(ConsentStatus.DENIED)
    adPersonalization(ConsentStatus.DENIED)
}

// Chỉ khi policy thật đã cho analytics, không được tự grant ads:
Firebase.analytics.setConsent {
    analyticsStorage(ConsentStatus.GRANTED)
    adStorage(ConsentStatus.DENIED)
    adUserData(ConsentStatus.DENIED)
    adPersonalization(ConsentStatus.DENIED)
}
~~~

Đoạn này **không được chạy trước startup gating architecture nếu nó vô tình khởi tạo SDK trước consent**; nó trình bày cách set consent **sau khi policy đã có trạng thái** trên SDK có config default-disabled. API Kotlin/versions và Gradle Firebase BoM cần kiểm theo integration; nếu app không dùng Firebase, không giả định các SDK MMP khác có cùng semantics.

### 13.2. Bảng mapping cần chủ ý

| User selection | App analytics SDK | App attribution SDK | Firebase Consent Mode |
| --- | --- | --- | --- |
| Deny all | OFF | OFF | 4 loại `DENIED` |
| Analytics only | Analytics on khi legal/SDK gate valid | OFF | Analytics `GRANTED`; ads 3 loại `DENIED` |
| Attribution only, iOS ATT denied | Analytics OFF | IDFA/cross-company tracking OFF | Không tự grant ad storage/user data |
| Attribution only, iOS ATT authorized | Analytics OFF | MMP có thể chạy theo scope/basis | Ad consent types theo actual contract |
| Personalization only, nhưng attribution denied | Không tự bật analytics | Không tự chạy ad ID MMP | Không cấp ad user data/storage trái purpose |
| Consent revoked | OFF/cancel queued events | OFF/clear IDs per vendor capability | Gửi `DENIED` và disable collection khi applicable |

Một checkbox `ad_personalization` có thể phải có phụ thuộc cụ thể theo vendor/legal basis. **Đừng map 1:1 các nút UI thành flags Google mà không rà vendor specs**, cũng đừng âm thầm tăng quyền vì API muốn các flags có “giá trị hợp lệ”.

## 14. Firebase trên Android: default-disabled phải có trong final merged manifest

Firebase Analytics mặc định thu collection nếu được cấu hình bình thường. Để chặn trước user consent, tài liệu Firebase hướng dẫn bật/tắt từ **AndroidManifest** và runtime API. <https://firebase.google.com/docs/analytics/android/configure-data-collection>.

### 14.1. Release manifest fragment

~~~xml
<!-- app/src/main/AndroidManifest.xml — bên trong <application> -->
<meta-data
    android:name="firebase_analytics_collection_enabled"
    android:value="false" />
<meta-data
    android:name="google_analytics_default_allow_analytics_storage"
    android:value="false" />
<meta-data
    android:name="google_analytics_default_allow_ad_storage"
    android:value="false" />
<meta-data
    android:name="google_analytics_default_allow_ad_user_data"
    android:value="false" />
<meta-data
    android:name="google_analytics_default_allow_ad_personalization_signals"
    android:value="false" />
~~~

Trích đoạn này chỉ kiểm soát **Firebase/Google Analytics** theo phiên bản hỗ trợ và default policy. Nó **không** chặn mọi SDK khác: MMP, Crashlytics, AdMob, web pixels, FCM có data collection behavior riêng. Firebase có `firebase_analytics_collection_deactivated` để **vô hiệu hóa lâu dài**; nếu app có ý định bật analytics sau user consent, không đặt `deactivated=true` rồi kỳ vọng runtime `setAnalyticsCollectionEnabled(true)` mở lại. [Firebase analytics configuration](https://firebase.google.com/docs/analytics/android/configure-data-collection).

### 14.2. Quy tắc đúng lúc gọi runtime API

1. Trước khi release, verify **merged APK/AAB manifest** đúng values, không chỉ file `src/main`; SDK AAR hoặc flavor overlay có thể merge thay.
2. Nếu SDK auto-inits, không chỉ dựa vào `Application.onCreate` để khóa; **đã phải có default-disabled packaging** và hiểu thứ tự provider.
3. Load persisted consent, subject/policy version, reset Google collection/consent phù hợp; với permission chưa rõ giữ **OFF**.
4. Nếu eligible cho analytics, gọi `setConsent` trước khi `setAnalyticsCollectionEnabled(true)`; **không** tự bật ad types.
5. Khi user rút consent, `setAnalyticsCollectionEnabled(false)` và set denied states; chặn app event queue **trước khi** thực thi async SDK calls.
6. Lưu ý `setAnalyticsCollectionEnabled` có thể **persist qua app restarts**, override resource default. Cold-start bootstrap phải kiểm trạng thái thật, nhất là sau user A→B và OS/device backup restore; đừng giả manifest false luôn reset runtime true.
7. Kiểm riêng `FirebaseInitProvider` và SDK nào auto-config/app instance id; không tuyên bố đã chặn mọi packets nếu không có network evidence.

### 14.3. Khi SDK auto-init không hỗ trợ mục tiêu

Nếu vendor không thể tắt identifier generation hoặc network collection trước consent bằng cấu hình hỗ trợ, có thể cần:
- remove/exclude SDK khỏi bản build/feature chưa được phép;
- đổi integration để manual initialization khi vendor hỗ trợ;
- cô lập adapter/feature trên variant chỉ chạy sau consent;
- thay SDK bằng measurement API không thu person-level identity.

**Không** khuyên xóa `ContentProvider` một cách mù quáng khiến Firebase/WorkManager khác hoạt động lỗi. Phải xem Android Startup manifest, SDK docs và test chức năng core. Code “chỉ không logEvent” **không đạt** mục tiêu strict no-tracking-before-consent nếu SDK còn tự gọi mạng.

## 15. Firebase trên iOS: Info.plist defaults và ATT là hai cổng khác

Tài liệu [Firebase Analytics iOS data collection](https://firebase.google.com/docs/analytics/ios/configure-data-collection) cho phép khởi đầu `FIREBASE_ANALYTICS_COLLECTION_ENABLED=NO` và bật/tắt về sau qua `Analytics.setAnalyticsCollectionEnabled`. Google consent mode iOS cung cấp cờ default cho bốn loại consent, nhưng đây **không** thay thế ATT khi tracking theo định nghĩa Apple. <https://developers.google.com/tag-platform/security/guides/app-consent?platform=ios>.

### 15.1. Info.plist trích đoạn

~~~xml
<!-- Các phần tử bên trong <dict> của Info.plist -->
<key>FIREBASE_ANALYTICS_COLLECTION_ENABLED</key>
<false/>
<key>GOOGLE_ANALYTICS_DEFAULT_ALLOW_ANALYTICS_STORAGE</key>
<false/>
<key>GOOGLE_ANALYTICS_DEFAULT_ALLOW_AD_STORAGE</key>
<false/>
<key>GOOGLE_ANALYTICS_DEFAULT_ALLOW_AD_USER_DATA</key>
<false/>
<key>GOOGLE_ANALYTICS_DEFAULT_ALLOW_AD_PERSONALIZATION_SIGNALS</key>
<false/>
~~~

Chỉ áp khi **Firebase Analytics**/Google consent mode tương thích, theo build config thật. Các privacy defaults khác với `NSUserTrackingUsageDescription`: Apple OS ATT prompt do `ATTrackingManager` điều khiển, không do Firebase Config. Một SDK MMP riêng có thể cần manual-start/disable auto-IDFA riêng.

### 15.2. Swift API minh họa

~~~swift
import FirebaseAnalytics

// Sau khi đã thiết lập cấu hình Firebase với mặc định
// collection OFF và policy xét eligibility:
Analytics.setConsent([
    .analyticsStorage: .granted,
    .adStorage: .denied,
    .adUserData: .denied,
    .adPersonalization: .denied
])
Analytics.setAnalyticsCollectionEnabled(true)

// Khi rút consent Analytics:
Analytics.setAnalyticsCollectionEnabled(false)
Analytics.setConsent([
    .analyticsStorage: .denied,
    .adStorage: .denied,
    .adUserData: .denied,
    .adPersonalization: .denied
])
~~~

Đây là mẫu **riêng cho nhánh analytics granted**, không dùng để gọi MMP khi ATT denied. Trên thực tế cần kiểm imports/SDK version và xử lý async/actor lifecycle. API `setAnalyticsCollectionEnabled` có **persisted override across app executions**, nên app không tự bật lại do đọc thiếu consent khi cold-start. `FIREBASE_ANALYTICS_COLLECTION_DEACTIVATED=YES` là lựa chọn disable dài hạn/ưu tiên cao hơn runtime enable; không dùng cho SDK dự kiến bật theo consent.

## 16. Attribution không dùng định danh cá nhân: đo tăng trưởng vẫn có lựa chọn hợp lệ

Đội marketing cần biết chiến dịch hiệu quả nhưng **không có quyền tự tạo fingerprint** khi user từ chối ATT. Apple cung cấp [AdAttributionKit](https://developer.apple.com/documentation/adattributionkit) phát ra **signed postbacks** với cơ chế giới hạn thông tin/crowd anonymity; [Apple ad attribution overview](https://developer.apple.com/app-store/ad-attribution/) xác nhận AdAttributionKit **không cần ATT prompt** bởi nó thiết kế để hạn chế tracking cá nhân. Tuy nhiên một app đồng thời dùng SDK tracking khác **vẫn** phải tuân ATT cho hoạt động tracking đó.

### 16.1. Các lựa chọn theo mức định danh

| Phương pháp | Data cần | User-level identity? | Điều kiện/caveat |
| --- | --- | --- | --- |
| **AdAttributionKit**/SKAdNetwork | Campaign/postback đã giới hạn | Thông thường không cung cấp IDFA | Apple APIs/eligibility/network integration và privacy policy |
| Campaign click URL với UTM aggregate | Campaign source/medium | Không nhất thiết nếu tổng hợp đúng | Không gắn hashed email/click ID xuyên apps |
| Cohort aggregate số installs/activations | Bucket thời gian/chiến dịch | Không nếu cohort đủ lớn | K-anonymity/small-count suppression |
| In-house product analytics | Events nội bộ được giảm dữ liệu | Có thể có app-instance ID | Purpose/legal gate, retention và separation |
| Cross-company MMP identity | IDFA/GAID, click IDs/SDK payload | Có | **Consent purpose + OS/platform rules + vendor contracts** |
| Deterministic deep link with login | User action/redirect | Có thể là personal data khi gắn account | Chỉ mục đích được phép, không auto claim ATT exemption |
| “Probabilistic attribution” bằng IP/UA/device | Device fingerprint | Có khả năng re-identify | **Không dùng để lách ATT/fingerprinting policy** |

### 16.2. Khi đo bằng postback aggregate

- Không khôi phục individual ID bằng cách kết hợp **timestamp chính xác + IP + campaign nhỏ + order ID**.
- Nếu một cohort chỉ có **1 người**, báo cáo chi tiết có thể re-identify; dùng suppression/aggregation và window lớn hơn.
- Apple postbacks chịu **delay/thresholds/privacy limits**: không tự giả có đủ per-install events ngay sau click.
- Một install được attribution cho một campaign không tự có nghĩa app được phép gửi email/remarketing cho user ấy.
- Khi user không consent, có thể vẫn đánh giá broad channel metrics theo phương pháp tuân chính sách, nhưng **không điền giả per-user source**.
- Khi A/B testing marketing, đừng trộn cohort được theo dõi identity và cohort không đồng ý rồi so trực tiếp như samples tương đương.

### 16.3. Ví dụ nhầm lẫn hay gặp

Team thấy `IDFA unavailable` và quyết định gửi `SHA256(email)` cho MMP để “bảo vệ định danh”. Nhưng hashed email vẫn có thể gắn chéo hệ thống, và Apple nêu rõ **không được dùng identifier thay IDFA để tracking nếu ATT bị từ chối**. Đây là **vi phạm** chứ không phải kỹ thuật ẩn danh hóa. [Apple User Privacy and Data Use FAQ](https://developer.apple.com/support/user-privacy-and-data-use/).

## 17. Event schema và data minimization: attribution không là nhật ký mọi thao tác

Thiết kế event schema tách **business log cần để giao hàng** khỏi **optional measurement**. Nếu event logger nhận tự do mọi properties, lập trình viên dễ vô tình đưa access token/order_id/proof GPS vào analytics.

### 17.1. Tách bốn luồng

~~~mermaid
flowchart LR
 U["Mobile app action"]
 O["Operational event: order/proof/receipt"]
 A["Optional analytics adapter"]
 M["Optional attribution adapter"]
 S["Backend auth + order ledger"]
 T["Analytics collector (consented only)"]
 R["MMP or ad network (consented + OS gate)"]
 U --> O --> S
 U --> A --> T
 U --> M --> R
~~~

| Loại event | Schema minh họa | Không mang |
| --- | --- | --- |
| `proof_saved_locally` | `{kind, coarse_stage, elapsed_bucket}` | Proof bytes, order73, account/tenant, GPS |
| `onboarding_completed` | `{flow_variant, completion_bucket}` | Email, phone, raw session ID |
| `campaign_attribution` | `{campaign_id, network, coarse_window}` | IDFA/GAID nếu gates chưa hợp lệ |
| `proof_receipt_confirmed` | Operational ledger `{op_id, authoritative_receipt}` | **Không route vào MMP** |
| `account_security_warning` | Security audit với scope riêng | Không reuse làm remarketing segment |

### 17.2. Kotlin kiểu dữ liệu chặn raw PII ở compile-time

~~~kotlin
// Domain model chỉ đưa fields được review vào optional SDK.
// Demo: không expose accountId, tenantId, orderId hoặc byte proof.
data class CoarseOnboardingEvent(
    val flowVariant: String,
    val completedInBucket: String
)

interface OptionalAnalyticsPort {
    fun logOnboarding(event: CoarseOnboardingEvent)
}

// Tránh API này ở mọi call site:
// fun logEvent(name: String, parameters: Map<String, Any>)
// vì dễ lọt thông tin nhạy cảm và bypass compiler checks.
~~~

Không coi typed API là bảo vệ tuyệt đối: `flowVariant` vẫn có thể chứa PII nếu input không validate. Cần allowlist values, review event catalog và **runtime gate trước enqueue/send**. Nếu SDK tự thu IP/device identifiers qua network request, một data class sạch không kiểm soát hết; phải audit network/vendor.

### 17.3. Attribution không quyết định quyền nghiệp vụ

Một SDK trả campaign source “C1” không quyết định A có quyền upload `proof-73`; backend vẫn xác thực A/org-1 và dedup `op-73`. Không gửi campaign ID như auth header để backend tin một user. Attribution là **đo quảng cáo**, không là identity/authorization.

## 18. Consent state machine: fail-closed cho startup, revocation và process death

Một Boolean `consent=true` không biểu diễn đủ các trạng thái đang tải, version đổi, người dùng rút, ATT restricted hoặc SDK đang tắt. Cần máy trạng thái có **epoch** tăng sau mỗi thay đổi để vô hiệu callbacks và pre-consent events cũ.

### 18.1. State transitions

~~~mermaid
flowchart TD
 A["BOOTSTRAP_UNKNOWN: optional OFF"]
 B["LOADING choices/policy + OS status"]
 C["NEEDS_CHOICE / DENIED: optional OFF"]
 D["ELIGIBLE for specified purposes"]
 E["ACTIVE: allowed SDK subset"]
 F["REVOKING: block enqueue immediately"]
 G["STOPPED: purge pending, revoke vendor ID"]
 H["ACCOUNT_SWITCH: increase epoch, separate subject"]
 I["POLICY_EXPIRED: require new selection"]
 A --> B
 B -->|unknown/denied| C
 B -->|valid + OS allowed| D --> E
 E -->|user withdraws| F --> G --> C
 E -->|A→B| H --> B
 E -->|new notice version| I --> C
 C -->|new explicit consent| D
~~~

### 18.2. Một event được chấp nhận khi nào?

Một event tùy chọn chỉ được enqueue và gửi nếu đồng thời:

\[
\text{Allowed}(e,t)=C_{\text{purpose}}(t)\land P_{\text{policy}}(t)\land O_{\text{OS}}(t)\land V_{\text{vendor}}(t)\land S_{\text{subject}}(e,t)\land E_{\text{epoch}}(e,t).
\]

Trong đó:
- \(C\): consent đúng purpose ở thời điểm xét;
- \(P\): version và lựa chọn còn hợp lệ;
- \(O\): ATT (iOS tracking), platform AD ID/các permission (Android) nếu liên quan;
- \(V\): SDK được thẩm định, settings/data transfer hợp lệ và UMP nếu quảng cáo Google;
- \(S\): đúng account/guest scope, không lấy A sang B;
- \(E\): event sinh trong epoch hiện hành, chưa bị revoke.

Khi một yếu tố **unknown**, điều kiện coi là false cho optional SDK. Đây là **policy mẫu nghiêm ngặt** của bài, không phải biểu thức pháp lý chung; với nontracking analytics thì \(O\) không yêu cầu ATT và với operational work thì dùng gate khác.

### 18.3. Atomicity và thứ tự rút quyền

Khi người dùng bấm **Từ chối** hoặc **Rút consent**:
1. **Đồng bộ:** cập nhật runtime gate thành REVOKING/increase epoch **trước** khi chờ I/O.
2. Chặn enqueue, gửi event mới/ID request và các pending jobs chưa bắt đầu.
3. Tắt SDK collection theo vendor API, xử lý callbacks đến muộn và triage requests in-flight.
4. Clear local queued optional payloads, disconnect old app instance/user ID khi có API.
5. Persist consent denial/version/timestamp; xử lý failure của persistence với policy fail-closed.
6. Notify server/vendor theo deletion/withdrawal policy nếu dữ liệu đã gửi trước đó cần xóa/giới hạn; **disable local không xóa dữ liệu server tự động**.
7. Nếu session A→B, clear identity A trước khi khởi chạy optional SDK cho B.
8. Giữ nguyên core operational outbox/proof của A; không xóa chứng từ để “xóa tracking”.

Đối với requests đã được gửi lên network trước thời điểm user rút, app có thể không thu hồi bytes; xử lý theo retention/deletion và legal obligations. **Không hứa “tức thì xóa sạch dữ liệu đã gửi” nếu nhà cung cấp chưa có xác nhận**.

## 19. Data deletion, reset identifiers và thay đổi account trên shared device

Consent có vòng đời không trùng lifecycle login. Một user có thể rút consent khi app vẫn đăng nhập; một thiết bị có thể dùng luân phiên A/B; một SDK có thể lưu installation ID ổn định qua logout.

### 19.1. Ma trận account/consent riêng

| Điều kiện | App analytics | Attribution | Operational outbox |
| --- | --- | --- | --- |
| Guest, chưa consent | OFF | OFF | Feature cần user login thì chờ |
| Guest granted analytics only | Chỉ analytics theo guest scope | OFF | Không mang campaign ID làm auth |
| A consent ad attribution, iOS ATT authorized | Có thể bật đúng SDK/purpose của A | Theo scope A | Proof A vẫn private |
| A logout, B chưa consent | OFF và detach A user identity | OFF; stop A jobs/IDs | **Không xóa proof A chưa ACK** |
| B granted analytics, ad denied | Analytics B với identity riêng nếu hợp lệ | OFF | Order91 của B |
| B được OS ATT authorized nhưng chưa ad consent | Không tự bật ads | OFF | Backend B→73 =403 |
| User A revoke analytics khi app background | OFF khi callback/worker wake | Bảo vệ mọi optional queues | Upload A vẫn theo auth |
| ATT changed to denied in Settings | Không ảnh hưởng nontracking analytics nếu lawful | Identity-level iOS tracking OFF | Business flow còn hoạt động |
| App policy version changed | Re-evaluate optional purposes | OFF until eligible | Durable outbox không xóa |
| User asks delete account/data | Stop/revoke/delete theo scope và luật | Delete attribution IDs theo vendor APIs | Fulfill retention/legal requirements |

### 19.2. Consent audit không thành tracking cookie

Nếu app lưu `subjectKey` để nhớ lựa chọn, key cần phục vụ đúng mục đích/audit và hạn chế kết nối chéo. Không tạo permanent device tracking identifier từ consent audit key. User có thể muốn **lưu trạng thái Denied** sau restart, tránh hỏi lại liên tục; lưu `denied` không phải “marketing event”. Subject A/B phải tách privacy record và không dùng shared preference “consentGranted=true” toàn device khi nhiều người dùng.

### 19.3. Offline và hỏng storage

- Khi consent store corrupt/mất: **unknown ⇒ optional OFF**, hiển thị Privacy Center khi thích hợp.
- Khi device offline: không gửi cached analytics events chưa được phép, không tự grant vì không tải được CMP/legal config.
- Khi process bị OS kill: packaging defaults giữ SDK không collection cho tới khi policy được kiểm lại; nếu SDK persisted runtime true, phải có cơ chế kiểm chặn trước auto collection.
- Khi app update làm đổi vendors: consent cho vendor/purpose cũ **không tự** cho phép data usage mới nếu materially different.
- Khi user xóa GAID: không khôi phục mapping ID cũ/new bằng fingerprint.
- Khi user delete account: xóa/giới hạn optional data theo privacy deletion workflow; lưu operational receipts theo retention nghĩa vụ riêng, không làm lộ A cho B.

## 20. Kotlin: policy thuần kiểm purpose, subject, ATT và quyền vendor

Một bộ policy **thuần Kotlin** giúp kiểm logic trước khi chạm SDK thật. Nó phải nhận snapshot đã được xác minh từ privacy store và OS; bản thân nó **không thể** kiểm Android merged manifest hay network của SDK nếu integration bỏ qua gate.

### 20.1. Model và biểu thức quyền

~~~kotlin
enum class OptionalPurpose {
    ANALYTICS,
    AD_ATTRIBUTION,
    AD_PERSONALIZATION
}

enum class UserChoice {
    UNKNOWN, DENIED, GRANTED
}

enum class OperatingPlatform {
    ANDROID, IOS
}

enum class AttState {
    NOT_DETERMINED, AUTHORIZED, DENIED, RESTRICTED,
    NOT_APPLICABLE
}

data class PrivacySnapshot(
    val subject: String,
    val epoch: Long,
    val policyCurrent: Boolean,
    val platform: OperatingPlatform,
    val att: AttState,
    val choices: Map<OptionalPurpose, UserChoice>,
    val sdkApproved: Boolean,
    val adsVendorReady: Boolean
)

data class OptionalEvent(
    val purpose: OptionalPurpose,
    val subject: String,
    val capturedEpoch: Long
)

fun allowedForOptionalSdk(
    snapshot: PrivacySnapshot,
    event: OptionalEvent
): Boolean {
    if (!snapshot.policyCurrent || !snapshot.sdkApproved) {
        return false
    }
    if (event.subject != snapshot.subject ||
        event.capturedEpoch != snapshot.epoch) {
        return false
    }
    if (snapshot.choices[event.purpose] != UserChoice.GRANTED) {
        return false
    }
    val isAdPurpose =
        event.purpose != OptionalPurpose.ANALYTICS
    if (isAdPurpose && !snapshot.adsVendorReady) {
        return false
    }
    // Fixture: cả hai ad purposes dùng cross-company tracking
    // khi platform là iOS. Non-tracking ad methods dùng
    // policy khác, không đi qua identity-level gate này.
    if (isAdPurpose &&
        snapshot.platform == OperatingPlatform.IOS &&
        snapshot.att != AttState.AUTHORIZED) {
        return false
    }
    return true
}

fun mayReadAdvertisingIdentifier(
    snapshot: PrivacySnapshot,
    adPermissionPresent: Boolean,
    identifierAvailable: Boolean
): Boolean {
    val event = OptionalEvent(
        OptionalPurpose.AD_ATTRIBUTION,
        snapshot.subject,
        snapshot.epoch
    )
    if (!allowedForOptionalSdk(snapshot, event)) return false
    return when (snapshot.platform) {
        OperatingPlatform.IOS ->
            snapshot.att == AttState.AUTHORIZED &&
                identifierAvailable
        OperatingPlatform.ANDROID ->
            adPermissionPresent && identifierAvailable
    }
}
~~~

**Giới hạn thiết kế:** `OperatingPlatform.IOS` trong Kotlin là model dễ test cross-platform policy, không là Android app tự hỏi ATT được. Apple ATT status thực phải được **Swift/iOS integration** cấp; Android platform không có ATT, chỉ cần OS/AD_ID/vendor policy riêng. Biến `adsVendorReady` tượng trưng cho việc CMP/UMP và SDK contract được kiểm, **không** tự chứng minh legal consent. `sdkApproved` chỉ là evidence từ governance, không nên cho remote API không tin cậy tự đặt.

### 20.2. Điều gì xảy ra khi subject/epoch đổi?

Nếu A đã cho ad attribution ở epoch7, event được tạo với `subject=A/capturedEpoch=7`. Khi B login, snapshot `subject=B/epoch=8`, event A bị từ chối ngay cả khi B cũng đồng ý. Khi A revoke consent, epoch tăng, event cũ bị từ chối dù later A lại grant. Điều này ngăn replays vô ý; không thay server-side data deletion.

## 21. JUnit: ma trận âm cho Kotlin policy

Những test sau chạy ở tầng JVM nếu đặt code mục 20 trong source và có JUnit4 dependency. Chúng chỉ chứng minh logic Boolean, chưa chạy Google Play services/Firebase/real SDK.

### 21.1. Test cases

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ConsentGatePolicyTest {
    private val baseline = PrivacySnapshot(
        subject = "A",
        epoch = 7,
        policyCurrent = true,
        platform = OperatingPlatform.IOS,
        att = AttState.AUTHORIZED,
        choices = mapOf(
            OptionalPurpose.ANALYTICS to UserChoice.GRANTED,
            OptionalPurpose.AD_ATTRIBUTION to UserChoice.GRANTED,
            OptionalPurpose.AD_PERSONALIZATION to UserChoice.DENIED
        ),
        sdkApproved = true,
        adsVendorReady = true
    )

    private fun event(
        purpose: OptionalPurpose,
        subject: String = "A",
        epoch: Long = 7
    ) = OptionalEvent(purpose, subject, epoch)

    @Test fun analyticsDoesNotRequireAppleAtt() {
        val snapshot = baseline.copy(att = AttState.DENIED)
        assertTrue(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.ANALYTICS)
            )
        )
    }

    @Test fun adAttributionRequiresAttAuthorizedOnIos() {
        val snapshot = baseline.copy(att = AttState.DENIED)
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.AD_ATTRIBUTION)
            )
        )
    }

    @Test fun attAuthorizedDoesNotOverrideUserDenial() {
        val snapshot = baseline.copy(
            choices = baseline.choices +
                (OptionalPurpose.AD_ATTRIBUTION to UserChoice.DENIED)
        )
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.AD_ATTRIBUTION)
            )
        )
    }

    @Test fun unknownChoiceIsFailClosed() {
        val snapshot = baseline.copy(
            choices = emptyMap()
        )
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.ANALYTICS)
            )
        )
    }

    @Test fun eventFromAccountAMustNotBecomeAccountBEvent() {
        val snapshot = baseline.copy(subject = "B", epoch = 8)
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.AD_ATTRIBUTION)
            )
        )
    }

    @Test fun oldEpochMustNotReplayAfterRevoke() {
        val snapshot = baseline.copy(epoch = 9)
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.ANALYTICS)
            )
        )
    }

    @Test fun changedPolicyMustBlockOldGrant() {
        val snapshot = baseline.copy(policyCurrent = false)
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.ANALYTICS)
            )
        )
    }

    @Test fun adsVendorNotReadyMustBlockAttribution() {
        val snapshot = baseline.copy(adsVendorReady = false)
        assertFalse(
            allowedForOptionalSdk(
                snapshot,
                event(OptionalPurpose.AD_ATTRIBUTION)
            )
        )
    }

    @Test fun androidNeedsAdIdPermissionAndAvailableId() {
        val snapshot = baseline.copy(
            platform = OperatingPlatform.ANDROID,
            att = AttState.NOT_APPLICABLE
        )
        assertFalse(
            mayReadAdvertisingIdentifier(
                snapshot, adPermissionPresent = false,
                identifierAvailable = true
            )
        )
        assertFalse(
            mayReadAdvertisingIdentifier(
                snapshot, adPermissionPresent = true,
                identifierAvailable = false
            )
        )
        assertTrue(
            mayReadAdvertisingIdentifier(
                snapshot, adPermissionPresent = true,
                identifierAvailable = true
            )
        )
    }

    @Test fun deniedPersonalizationRemainsDenied() {
        assertFalse(
            allowedForOptionalSdk(
                baseline,
                event(OptionalPurpose.AD_PERSONALIZATION)
            )
        )
    }
}
~~~

### 21.2. Đọc kết quả cho đúng tầng

- Nếu test `analyticsDoesNotRequireAppleAtt` PASS, không có nghĩa **mọi** analytics SDK không bao giờ tracking: phải phân loại vendor/data flow; chỉ trường hợp fixture analytics **thuần nội bộ** không thuộc Apple tracking.
- Nếu test `androidNeedsAdIdPermissionAndAvailableId` PASS, không nghĩa GAID thực đã được đọc hoặc user đã đồng ý quảng cáo. Snapshot giả định cả consent và vendor gate hợp lệ.
- Nếu `eventFromAccountA...` PASS, chưa chứng minh SDK vendor xóa `userId=A` sau logout; cần device/network test.
- Nếu một SDK tự gửi trước khi app gọi `allowedForOptionalSdk`, mọi unit test trên hàm này vẫn xanh; QA phải xác minh **chẳng có đường bypass gate**.

### 21.3. Bất biến bất đồng bộ cần test ngoài JUnit thuần

| Race | Assertion cần |
| --- | --- |
| Consent store đang load, SDK callback init chạy sớm | Không optional request/ID trước first allow |
| User revoke trong khi event được tạo | Enqueue bị chặn theo epoch mới |
| Pending SDK event đang chuẩn bị upload | Recheck consent trước network dispatch; vendor purge nếu có |
| A logout/B login, callback A đến | Không gửi app marketing event hay UI data A theo B |
| App process bị kill giữa lưu consent | Restart fail-closed và không resurrect permissions |
| ATT Settings chuyển `authorized→denied` | App resume kiểm lại, dừng MMP tracking |
| UMP refresh error offline | Strict app policy closed nếu không có valid consent evidence |
| Deferred deep link mang campaign ID khi deny | Không gắn ID user hoặc gửi MMP |
| SDK persisted `collectionEnabled=true` sau revoke | Cold start disable trước bất kỳ collection thật nào |

## 22. Android integration: gọi SDK chỉ sau cả packaged default và policy

Bộ code thuần ở trên là một tầng. Khi lắp vào Android app thực, phải kiểm pipeline trên **final APK/AAB**, không trông đợi `Application.onCreate` vô hiệu hóa `ContentProvider` đã chạy trước.

### 22.1. Kiến trúc adapter

~~~text
Android package startup
  ├─ Merged manifest: optional analytics defaults disabled
  ├─ SDK providers auto-init? review explicitly
  └─ Application/Application-level bootstrap:
       1. Load scoped consent & notice version
       2. Resolve OS/data policy + AD_ID/GAID conditions
       3. UMP consent refresh for Google ads if used
       4. Compose privacy choices UI when needed
       5. Policy allows purpose → optional SDK adapter start
       6. Event capture → gate → validated queue → gate → send

On revoke/account switch:
  1. close gate and increment epoch
  2. disable optional SDK collection and attribution
  3. purge optional event queue, update consent mode denied
  4. vendor erase/disable identity if supported
  5. keep operational proof/outbox unaffected
~~~

### 22.2. Tránh lưu một cờ grant toàn thiết bị

~~~kotlin
// BAD for a shared device with accounts A/B:
val broadConsent = sharedPreferences.getBoolean(
    "tracking_allowed", false
)

// GOOD policy model (illustrative, not a complete DB implementation):
data class SubjectConsentKey(
    val subject: String,       // opaque guest or user scope
    val policyVersion: String,
    val purpose: OptionalPurpose
)

// A persisted lookup must match all key fields. When B logs in,
// do not load A's consent into B's SDK identity.
~~~

### 22.3. Một adapter không thể bảo đảm mọi network request khi vendor queue riêng

~~~kotlin
interface OptionalSdkAdapter {
    fun startForPurpose(purpose: OptionalPurpose)
    fun stopForPurpose(purpose: OptionalPurpose)
    fun clearPendingEvents()
    fun detachSubject()
}

// Production implementation must document whether stop() is
// synchronous and what happens to already-in-flight requests.
// Keep the gate CLOSED before invoking asynchronous stop calls.
~~~

**Không gửi mẫu này như “đã chạy trên device”**; nó là interface design. Mỗi vendor SDK có lifecycle và data deletion API khác nhau. Một SDK không hỗ trợ clear pending/cache phải có mitigation + vendor retention workflow; app không được khẳng định mọi dữ liệu server đã xóa chỉ vì stop() hoàn tất.

### 22.4. Android integration release gates

- Package Android Manifest có default analytics/consent denial **và** không vô tình thêm AD_ID từ AAR ngoài policy.
- Không có auto-init MMP/ads data path trước opt-in; kiểm providers/AndroidX Startup.
- UMP (nếu dùng Google ads) gọi update mỗi launch, privacy options entry khi cần, `canRequestAds` không tự mở ad attribution.
- Khi user rút quyền, Firebase `setAnalyticsCollectionEnabled(false)`, denied consent types và vendor MMP stop.
- Thực thi tests API33+, GAID unavailable/device không có Play services, background/relaunch và account switch.
- Consent denied vẫn hoàn thành đơn/`proof-73`, backend authorization và duplicate prevention đúng.
- Network/proxy captures của release build không có unauthorized vendor identity payloads.

## 23. Swift và XCTest: cùng consent gate, ATT thật chỉ có trên iOS

Một iOS app cần tách **policy logic** khỏi thao tác gọi `ATTrackingManager` và SDK marketing. Unit tests không nên bật ATT prompt trong mỗi lần chạy; dùng trạng thái mock để kiểm logic, còn instrumentation/device tests sẽ quan sát OS actual prompt.

### 23.1. Policy thuần Swift

~~~swift
import Foundation

enum MeasurementPurpose: Hashable {
    case analytics
    case adAttribution
    case adPersonalization
}

enum PrivacyChoice: Equatable {
    case unknown, denied, granted
}

enum ATTDecision: Equatable {
    case notDetermined, authorized, denied, restricted
}

struct IOSPrivacySnapshot {
    let subject: String
    let epoch: Int
    let policyCurrent: Bool
    let choices: [MeasurementPurpose: PrivacyChoice]
    let att: ATTDecision
    let sdkApproved: Bool
    let adVendorReady: Bool
}

struct MeasurementEvent {
    let purpose: MeasurementPurpose
    let subject: String
    let epoch: Int
}

func mayEmitOptionalMeasurement(
    _ event: MeasurementEvent,
    under snapshot: IOSPrivacySnapshot
) -> Bool {
    guard snapshot.policyCurrent,
          snapshot.sdkApproved,
          event.subject == snapshot.subject,
          event.epoch == snapshot.epoch,
          snapshot.choices[event.purpose] == .granted else {
        return false
    }

    let needsCrossCompanyTracking =
        event.purpose != .analytics

    if needsCrossCompanyTracking {
        guard snapshot.adVendorReady,
              snapshot.att == .authorized else {
            return false
        }
    }
    return true
}
~~~

Trong fixture, `analytics` nghĩa **first-party/nontracking analytics** đã phân loại đúng. Nếu SDK analytics thực sự share data với doanh nghiệp khác để target ads/attribution, nó **cũng** phải đi qua ATT/consent tương ứng; đừng dùng enum `analytics` để “đổi tên” tracking và bypass.

### 23.2. XCTest cho những nhánh quan trọng

~~~swift
import XCTest

final class IOSConsentGateTests: XCTestCase {
    private var baseline: IOSPrivacySnapshot {
        IOSPrivacySnapshot(
            subject: "A",
            epoch: 7,
            policyCurrent: true,
            choices: [
                .analytics: .granted,
                .adAttribution: .granted,
                .adPersonalization: .denied
            ],
            att: .authorized,
            sdkApproved: true,
            adVendorReady: true
        )
    }

    private func event(
        _ purpose: MeasurementPurpose,
        subject: String = "A",
        epoch: Int = 7
    ) -> MeasurementEvent {
        MeasurementEvent(
            purpose: purpose,
            subject: subject,
            epoch: epoch
        )
    }

    func testAttDeniedBlocksAttribution() {
        let s = IOSPrivacySnapshot(
            subject: baseline.subject,
            epoch: baseline.epoch,
            policyCurrent: true,
            choices: baseline.choices,
            att: .denied,
            sdkApproved: true,
            adVendorReady: true
        )
        XCTAssertFalse(
            mayEmitOptionalMeasurement(
                event(.adAttribution), under: s
            )
        )
    }

    func testAttAuthorizedDoesNotOverridePurposeDenial() {
        XCTAssertFalse(
            mayEmitOptionalMeasurement(
                event(.adPersonalization), under: baseline
            )
        )
    }

    func testNonTrackingAnalyticsDoesNotNeedAtt() {
        let s = IOSPrivacySnapshot(
            subject: "A",
            epoch: 7,
            policyCurrent: true,
            choices: baseline.choices,
            att: .restricted,
            sdkApproved: true,
            adVendorReady: true
        )
        XCTAssertTrue(
            mayEmitOptionalMeasurement(
                event(.analytics), under: s
            )
        )
    }

    func testUnknownConsentIsClosed() {
        let s = IOSPrivacySnapshot(
            subject: "A",
            epoch: 7,
            policyCurrent: true,
            choices: [:],
            att: .authorized,
            sdkApproved: true,
            adVendorReady: true
        )
        XCTAssertFalse(
            mayEmitOptionalMeasurement(
                event(.analytics), under: s
            )
        )
    }

    func testAccountSwitchBlocksOldCallback() {
        let s = IOSPrivacySnapshot(
            subject: "B",
            epoch: 8,
            policyCurrent: true,
            choices: baseline.choices,
            att: .authorized,
            sdkApproved: true,
            adVendorReady: true
        )
        XCTAssertFalse(
            mayEmitOptionalMeasurement(
                event(.adAttribution), under: s
            )
        )
    }

    func testOldEpochBlocksReplayAfterRevocation() {
        let s = IOSPrivacySnapshot(
            subject: "A",
            epoch: 9,
            policyCurrent: true,
            choices: baseline.choices,
            att: .authorized,
            sdkApproved: true,
            adVendorReady: true
        )
        XCTAssertFalse(
            mayEmitOptionalMeasurement(
                event(.adAttribution), under: s
            )
        )
    }
}
~~~

**Giới hạn:** Đây là test policy; kết quả vẫn cần compile với target/SWIFT_VERSION thực, không hứa đã chạy Xcode. Không có gì trong test này chặn SDK Objective-C `+load` hoặc tự gửi IDFA; đòi release device/network evidence.

### 23.3. Bridge ATT API — minh họa chính xác quyền

~~~swift
import Foundation
import AppTrackingTransparency
import AdSupport

@MainActor
func requestATTOnlyIfNeeded(
    trackingPurposeGranted: Bool,
    completion: @escaping (
        ATTrackingManager.AuthorizationStatus
    ) -> Void
) {
    let existing = ATTrackingManager.trackingAuthorizationStatus

    // Chỉ gọi khi app thực sự tracking và user purpose
    // đã cho phép; UI đang active để hiển thị prompt.
    guard trackingPurposeGranted,
          existing == .notDetermined else {
        completion(existing)
        return
    }

    ATTrackingManager.requestTrackingAuthorization {
        status in
        DispatchQueue.main.async {
            completion(status)
        }
    }
}

func idfaOnlyWhenEligible(
    purposeAndVendorAllowed: Bool
) -> UUID? {
    guard purposeAndVendorAllowed,
          ATTrackingManager.trackingAuthorizationStatus ==
            .authorized else {
        return nil
    }
    let value = ASIdentifierManager.shared()
        .advertisingIdentifier
    let zero = UUID(
        uuidString: "00000000-0000-0000-0000-000000000000"
    )!
    return value == zero ? nil : value
}
~~~

Đoạn này dùng **AppTrackingTransparency + AdSupport**, cần `NSUserTrackingUsageDescription` và đúng OS/device. **Không được gọi `idfaOnlyWhenEligible` với `purposeAndVendorAllowed=true` trước khi privacy store/legal gate thực sự pass.** MPP/MMP integrations còn phải kiểm SDK có tự đọc IDFA hoặc fingerprint ở nơi khác. ATT prompt có thể không xuất hiện nếu OS/parental restrictions/bật disable trong settings; **status trả về** mới là nguồn OS authority. App không nhắc lặp để ép user.

## 24. Kiểm thử thực tế: chứng minh “zero unauthorized tracking trước consent”

Không thể chứng minh "không gửi identifier" chỉ bằng unit tests về Boolean. Cần **static audit + dynamic network trace + SDK configuration + OS permissions** của chính signed build. Các tests phải tránh dùng payload/credential production và không làm rò dữ liệu test sang vendor marketing thật.

### 24.1. Mô hình test hai pha

~~~text
PHASE A — Before consent:
1. Fresh install with no persisted choices, network ON.
2. Start process cold (including auto-start providers/plug-ins).
3. Capture DNS/TLS endpoint destinations and SDK callbacks.
4. Do NOT tap any consent button for a defined test window.
5. Assert no IDFA/GAID read by app/vendor for optional tracking.
6. Assert no optional analytics/MMP/ad identity traffic or queue.
7. Verify core login/order/proof can work with appropriate auth.
8. Kill/restart, switch network, background/foreground.

PHASE B — After explicit purpose choice:
9. Grant analytics only; verify only approved analytics SDK.
10. Grant attribution but deny iOS ATT; verify no identity tracking.
11. Grant attribution + authorized ATT (separate device/account).
12. Verify only approved events/IDs; no proof/order/token payload.
13. Revoke; verify immediate new-event block, queued data purge,
    SDK disable and vendor retention/deletion workflow.
14. Logout A/login B with B unknown; assert A cannot leak.
15. Confirm operational proof-73/outbox/op-73 still correct.

All actual test outcomes remain NOT_RUN until executed.
~~~

### 24.2. Quan sát network khó hơn grep logcat

- SDK có thể mã hóa TLS; có thể xem **destination, timing, certificate/SNI/connection traces** nhưng cần instrumented test or network proxy/hook được cho phép để xác minh payload.
- Chặn toàn bộ mạng bằng firewall và thấy 0 requests **không chứng minh** app không queue event để gửi sau.
- Lặp test **sau reconnect/foreground/background/relaunch** để bắt delayed flush, device reboot nếu phù hợp.
- Dùng DNS/network logs, proxy thử nghiệm, SDK debug consoles, vendor SDK APIs và consent status logs; lưu **evidence redacted**, không lưu IDFA/GAID thật lâu.
- Dữ liệu HTTP3/QUIC hoặc certificate pinning có thể khiến một proxy không quan sát được; bổ sung platform/network observability và vendor audit, không suy zero leak.
- Test app's own custom attribution endpoints cùng SDK vendors; một redirector có thể gửi click ID trước UI.
- iOS TestFlight/signed Release, Android release minified/build variant có dependencies khác debug; kiểm đúng **binary được phân phối**.

### 24.3. Ma trận OS/device/lifecycle

| Test lane | Rủi ro phải bắt | Expected |
| --- | --- | --- |
| iOS ATT notDetermined | Prompt chỉ khi tracking purpose cần và UI active | No IDFA before authorization |
| iOS ATT denied | SDK MMP tìm alternate identifier | No tracking/fingerprinting |
| iOS ATT restricted | OS parental/device restrictions | Same blocked |
| iOS ATT authorized, purpose denied | OS allowed không override user | No SDK tracking |
| iOS analytics-only consent | Vendor first-party analytics | No cross-company ad tracking |
| Android API33+ no AD_ID | GAID zeros | No ID substitute/no crash |
| Android API33+ AD_ID declared, purpose denied | Permission present but not lawful | No GAID access |
| Android Google Play services unavailable | API unavailable | Graceful no tracking |
| Android/ios UMP refresh offline | Stale CMP state | Strict app policy, no blanket grant |
| Fresh install | No prior subject/consent | Packaged defaults off |
| Upgrade app | Persisted flags may override defaults | Revalidate before SDK behavior |
| A→B shared device | SDK identity/cache leakage | Clear A, require B choice |
| Background/WorkManager or BGTask | Late delayed event | Epoch gate and queue purge |
| Crash/force-stop/restart | Persisted collectionEnabled=true | Startup correctness from package |
| Privacy v3→v4 changed purposes | Old grant must be reviewed | Default OFF for new purpose |
| Device reset Advertising ID | ID changed/zero | No fingerprint re-link |
| Connection interrupted during revoke | Vendor ACK unknown | No new sends and deletion retry policy |
| WebView/deferred deep link | Browser/ad pixel outside native SDK | Same privacy obligations |

### 24.4. Khi một phương pháp đo chỉ có tín hiệu aggregation

Một Apple AdAttributionKit postback có thể không chứa user ID theo thiết kế; test expected là **postback xác thực được và đúng threshold/campaign/coarse conversion**, không yêu cầu IDFA để “so độ chính xác”. Một MMP vendor nói “ATT-less attribution” phải được kiểm **nó không fingerprint hoặc gắn cross-company identity**, chứ không chấp nhận slogan marketing làm evidence.

## 25. Đo tác động consent lên funnel mà không tạo kết quả sai lệch

Tỷ lệ `consent granted` không phải tỷ lệ “dữ liệu hợp lệ cho mọi marketing SDK”. Phải dùng **đúng mẫu số** và phân biệt ATT trong tập user được phép tracking, không dùng denominator là tất cả installs khi nói về OS prompt nếu chỉ một phần user thấy prompt.

### 25.1. Dataset đo lường tổng hợp (giả định, một cohort iOS)

~~~text
Cohort: 1,000 first launches (1000)
Privacy choice screen eligible + actually shown: 800
Ad attribution purpose GRANTED among shown: 320
Within these 320, ATT AUTHORIZED: 240
Remaining 80: ATT denied/restricted/notDetermined (combined)
Vendor-approved and policy current for all 240 in this
synthetic branch (not a real assertion).
Among those 240 eligible, 150 have a campaign postback
with appropriate policy and attribution method.
All numbers are independent synthetic sample statistics.
~~~

### 25.2. Tính đúng ba tỷ lệ

\[
\text{Purpose grant rate among shown}
  =\frac{320}{800}=40\%.
\]

\[
\text{ATT authorized conditional on purpose grant}
  =\frac{240}{320}=75\%.
\]

\[
\text{Eligible identity-attribution share of all launches}
  =\frac{240}{1000}=24\%.
\]

Và nếu tính “có campaign attribution trong eligible group”, số mẫu `150/240 = 62,5%`. Không được gọi `150/1000=15%` là **tỷ lệ chuyển đổi quảng cáo thực trên toàn bộ 1.000 người**: mẫu bị **selection bias** theo consent/ATT, không biết nguồn của nhiều users không thể đo.

### 25.3. Không tự gán unknown thành organic

Nếu MMP không thấy IDFA/GAID của một install, dashboard nên có **Unknown/Privacy Restricted** hoặc dùng aggregate postbacks thích hợp. Gán hết thành `organic` sẽ phóng đại organic share và làm mất độ chính xác ROI. “Consent rate của iOS thấp hơn Android” không nhất thiết cho biết campaign kém hơn; khác OS permission/CMP sample composition và người được hỏi.

### 25.4. Tỷ lệ không là permission

Marketing analyst thấy coverage chỉ 24% không được bật SDK cho 76% còn lại để tăng mẫu. Cần xem cách tối ưu **copy minh bạch và chất lượng product experience**, ưu tiên privacy-preserving aggregate measurement, kiểm bias bằng statistical methods, không dùng manipulative consent prompts hoặc tracking fingerprint. KPI privacy compliance (first-request-before-consent violations) phải là **0 theo tests** bất kể KPI attribution tăng/giảm.

## 26. Governance, compliance, dữ liệu SDK và release gate

Apple/Google Play yêu cầu product team chịu trách nhiệm với **third-party SDK behavior**, không chỉ code mình viết. Apple privacy manifest `PrivacyInfo.xcprivacy` cần khai data collection, tracking và required-reason APIs; Apple cấm fingerprinting, và App Store App Privacy labels phải phản ánh data actual. <https://developer.apple.com/documentation/bundleresources/privacy-manifest-files>, <https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api>.

Google Play [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) yêu cầu minh bạch về data thu/ chia sẻ và thông tin quyền riêng tư; [SDK requirements](https://support.google.com/googleplay/android-developer/answer/13323374) nhấn mạnh ứng dụng chịu trách nhiệm với SDK third-party có thể collect mặc định, nên consent và disclosure phải thực thi đúng.

### 26.1. Release checklist theo ownership

| Owner | Chịu trách nhiệm | Evidence |
| --- | --- | --- |
| Mobile iOS | ATT prompt/status, IDFA gate, default SDK off, privacy manifest | App release, Xcode/OS tests, traffic logs |
| Mobile Android | AD_ID merged manifest, GAID zero handling, Startup/provider review, UMP | APK manifest, device/network tests |
| Analytics engineer | Consent Mode v2 four types, event schema, export configuration | SDK status logs, event inventory |
| Growth/marketing | Attribution design, sample bias, no false organic, UTM | Aggregate measurement spec |
| Privacy/legal | Purpose/basis/notice, granularity, revocation/deletion, retention, cross-region | Approved policy/version/consent record |
| Security | Prohibition on secret/PII in SDK, vendor due diligence | Dependency/endpoint audit |
| Backend | Consent status reconciliation, deletion requests, identity mapping safeguards | API/log/test evidence |
| QA/release | Cold install, denial/revoke/account switch, physical OS matrix and signed builds | Case/run IDs, PASS/FAIL/NOT_RUN |

### 26.2. Các trạng thái release gate

- `PASS`: các test đã **thực thi** trên đúng artifact/OS và chứng minh assertion, có raw evidence đã redact.
- `FAIL_TRACKING_BEFORE_CONSENT`: SDK đã đọc ID hoặc gửi optional data khi chưa đủ permission.
- `FAIL_ATT_BYPASS`: ATT denied nhưng vẫn tracking/fingerprinting.
- `FAIL_SCOPE`: user analytics-only lại bật ads, hoặc A identity lan sang B.
- `FAIL_REVOCATION`: sau revoke còn enqueue/flush optional event ngoài quyền hoặc không xử lý vendor deletion.
- `FAIL_DATA_LEAK`: proof/order/token/GPS thô vào MMP, hoặc B thấy data A.
- `BLOCKED_INFRA`: không có device/proxy/debug access; không thể ghi PASS.
- `NOT_RUN`: chưa chạy.
- `BLOCKED_VENDOR`: vendor SDK không có cách ngăn auto-init/clear queue khi policy yêu cầu.
- `NO_GO`: mọi failure bắt buộc/P0 hoặc thiếu required evidence.

### 26.3. CI security và SDK upgrade

- Dependency lock/versioned Gradle/Podfile/SPM, SBOM/sdk inventory; lưu license/privacy manifest.
- Mỗi SDK update chạy lại **fresh-install no-consent network test**, vì vendor có thể thêm ContentProvider/Swift static initialization.
- Flag dùng để disable collection phải được xác nhận từ **final artifact** chứ không chỉ source.
- ATT OS state, CMP state và account subject phải được kiểm khi resume/login/revocation, tránh cache stale.
- Không gửi production identifiers đến SDK debug consoles; dùng test account/network/campaign.
- Remote config tắt SDK tùy chọn khi phát hiện leak, nhưng app bootstrap phải có **secure local default** không đợi remote flag.
- Gỡ ID/credential khỏi event payload, audit privacy retention và deletion requests.
- Business compliance không bị bỏ qua bởi “model attribution” hoặc “analytics optimization”: user privacy là cổng chặn riêng.

## 27. Ma trận 48 tình huống consent-first mobile attribution

Ma trận **GA-01…GA-48** là **kế hoạch kiểm thử chưa thực thi**. Các nhánh độc lập trừ khi được nêu rõ timeline. Fixture: Delivery iOS/Android, A/`org-1` có `proof-73` 18 MiB/`op-73`, B/`org-2` chỉ order91; privacy policy `privacy-v3`, purpose `analytics/ad_attribution/ad_personalization`, iOS ATT và Android GAID/UMP nếu tích hợp. Kỳ vọng là **hành vi đúng**, không là test đã PASS.

| ID | Tình huống | Expected/assertion |
| --- | --- | --- |
| **GA-01** | Fresh install, chưa có consent | Optional SDK collection/identifier access OFF |
| **GA-02** | Process cold start, consent store đang load | Gate UNKNOWN đóng, không optional event |
| **GA-03** | User từ chối tất cả các purpose | Analytics/MMP/ad personalization OFF |
| **GA-04** | User chỉ cho phép analytics | Không tự bật ad attribution/personalization |
| **GA-05** | User chỉ cho phép ad attribution | Không tự gửi product analytics cho SDK analytics |
| **GA-06** | Consent UI có checkbox opt-in tick sẵn | Fail privacy UI policy trong fixture |
| **GA-07** | Deny button bị giấu, app bắt Allow để lưu proof | Fail consent/Apple functionality policy |
| **GA-08** | Policy v3 có purpose mới nhưng grant từ v2 | New purpose UNKNOWN/DENIED cho tới khi đủ điều kiện |
| **GA-09** | iOS ATT `notDetermined`, purpose granted | Không IDFA/tracking trước ATT authorized |
| **GA-10** | iOS ATT `denied`, purpose granted | Không IDFA/cross-company tracking |
| **GA-11** | iOS ATT `restricted` | Không tracking, không prompt ép lại |
| **GA-12** | iOS ATT `authorized`, purpose denied | SDK MMP vẫn OFF |
| **GA-13** | iOS ATT `authorized` + purpose grant + vendor approved | Chỉ identity tracking đã được cho phép |
| **GA-14** | iOS ATT denied, SDK thử hashed email | **FAIL_ATT_BYPASS**; không fingerprint |
| **GA-15** | iOS ATT denied, dùng AdAttributionKit đúng flow | Đo privacy-preserving postbacks không IDFA |
| **GA-16** | iOS user đổi ATT authorized→denied trong Settings | On resume stop cross-company tracking |
| **GA-17** | Android target API33+, thiếu `AD_ID` | GAID zero; app degrade gracefully |
| **GA-18** | Android merged AAR tự thêm `AD_ID` | Audit manifest, không coi permission = consent |
| **GA-19** | Android có AD_ID, purpose denied | Không đọc GAID để kiểm “đã deny chưa” |
| **GA-20** | Android GAID all-zero/reset | Không dùng zero làm ID, không fingerprint re-link |
| **GA-21** | Android thiếu Google Play services | Không crash, non-identity attribution nếu hợp lệ |
| **GA-22** | UMP chưa update ở lần launch này | `canRequestAds` chưa được coi là true tự động |
| **GA-23** | UMP refresh trả lỗi/offline | Strict app policy không tự grant ad scope |
| **GA-24** | UMP canRequestAds true, user ad purpose denied | App ad attribution vẫn OFF |
| **GA-25** | Android SDK `ContentProvider` auto-inits trước `Application.onCreate` | Fail nếu optional ID/network trước gate |
| **GA-26** | iOS SDK config gọi trong `AppDelegate` trước privacy load | Fail nếu optional collection active |
| **GA-27** | Firebase Android manifest collection false, runtime override persisted true | Cold-start verify, không assume default đủ |
| **GA-28** | Firebase iOS `FIREBASE_ANALYTICS_COLLECTION_ENABLED=false`, một SDK khác auto sends | Fail inventory/network, check all SDKs |
| **GA-29** | Four Google consent types all default denied | Không được tự grant `ad_user_data` |
| **GA-30** | Analytics granted, ad storage denied | Only appropriate analytics calls |
| **GA-31** | App không gọi `logEvent` nhưng MMP tự gửi first open | Fail optional network test |
| **GA-32** | Không thấy request khi offline, app queue 20 events | Reconnect test phải bắt delayed flush |
| **GA-33** | A analytics+ad grant, logout/B login unknown | Clear A identity; B SDK OFF |
| **GA-34** | Callback event A epoch7 đến khi B epoch8 | Reject by subject/epoch |
| **GA-35** | User A revoke khi event mới đang enqueue | Gate close first, reject |
| **GA-36** | Revoke sau SDK đã upload trước đó | Stop new events và xử lý vendor deletion/retention |
| **GA-37** | Crash/force-stop giữa lưu consent | Restart conservative/optional OFF |
| **GA-38** | Anonymous guest consent được load khi B login | Không tự gắn choice guest vào B |
| **GA-39** | SDK queue có ID A sau logout | Purge/detach; không gửi dưới B |
| **GA-40** | User không consent analytics nhưng có `proof-73` pending | Core operational outbox còn hoạt động |
| **GA-41** | SDK marketing event chứa order ID/proof bytes | **FAIL_DATA_LEAK** |
| **GA-42** | SDK gửi token/precise GPS | **FAIL_DATA_LEAK**; rotate if secret leaked |
| **GA-43** | Backend B token GET order73 | HTTP403, không liên quan consent ads |
| **GA-44** | ACK lost, retry `op-73` nhiều lần | Server một `BB-73` side effect |
| **GA-45** | 1.000 launches, 800 shown, 320 ad grant | Grant among shown =40%, không 32% |
| **GA-46** | 320 ad granted, ATT 240 authorized | Conditional ATT=75%; eligible/all=24% |
| **GA-47** | 150/240 có campaign attribution | 62,5% in eligible; không suy toàn population |
| **GA-48** | Vendor SDK mới bật tracking pre-consent dù unit test xanh | **NO_GO**, SDK startup/network audit bắt buộc |

### 27.1. Coverage và bằng chứng tương ứng

| Nhóm | Case IDs | Evidence |
| --- | --- | --- |
| Purpose/notice | GA-01…GA-08 | Consent screen/choice records, legal/policy version |
| ATT và Apple tracking rules | GA-09…GA-16 | iOS status/device, SDK ID access audit |
| Android/GAID/UMP | GA-17…GA-24 | Merged manifest/API33+/CMP status/device |
| Auto-init/vendor config | GA-25…GA-32 | Process cold-start/network/SDK config |
| Revocation/shared-device | GA-33…GA-40 | Event epoch/subject, queue and operational outbox |
| Data security/metrics/release | GA-41…GA-48 | Payload lint, server403/receipt, math, release logs |

### 27.2. Test record chưa chạy phải ghi đúng

~~~json
{
  "caseId": "GA-25",
  "build": "DELIVERY-RELEASE-CANDIDATE",
  "platform": "android",
  "osApi": "NOT_SELECTED",
  "consentState": "UNKNOWN",
  "sdkInventoryVersion": "NOT_CAPTURED",
  "expected": "No optional ID read or network before consent",
  "networkTrace": null,
  "status": "NOT_RUN",
  "evidenceRunId": null
}
~~~

Khi thực thi, ghi timestamp app start/first consent display/first optional SDK start, actual SDK versions, OS/ABI/device, event IDs dạng synthetic, network destinations, policy version và status. **Không lưu raw device identifiers** trong file evidence chỉ để chứng minh privacy; dùng masked/opaque trace và kiểm băm có quyền nếu cần.

### 27.3. Đọc ma trận đúng ranh giới

**GA-12** (ATT allow nhưng purpose deny), **GA-19** (AD_ID permission có nhưng purpose deny), **GA-24** (UMP cho request ads nhưng app purpose deny) cùng dạy một nguyên lý: **một điều kiện kỹ thuật đúng không thay các điều kiện khác**. **GA-40** nhắc core business không bị vô hiệu hóa khi user từ chối marketing; **GA-48** nhắc unit tests không chứng minh vendor auto-init sạch.

## 28. Bài thực hành: xây consent gate trước SDK và đánh giá attribution coverage

### 28.1. Dữ kiện D1–D5 tự chứa và độc lập

Từng nhánh **P01–P20 độc lập** trừ khi có timeline nêu rõ. Không cộng số lượt từ các nhánh riêng hoặc giả tất cả user đã đồng ý một mục đích vì đã cấp quyền ATT.

**D1 — SDK startup và purpose:**

~~~text
App: Delivery, release Android/iOS.
Policy: privacy-v3.
Purposes: analytics, ad_attribution, ad_personalization.
Optional SDKs: AnalyticsSDK and AttributionSDK.
Default optional collection: OFF.
Cold start: consent store initially UNKNOWN.
User may choose only one purpose.
Server/order/proof operations remain core services.
Strict policy: no optional ID/network before valid gate.
~~~

**D2 — iOS ATT (các nhánh riêng):**

~~~text
ATT can be: notDetermined / authorized / denied / restricted.
A grants ad_attribution, ATT=denied (case X).
A grants ad_attribution, ATT=authorized (case Y).
A denies ad_attribution, ATT=authorized (case Z).
Another app integrates AdAttributionKit for aggregate postbacks.
Fingerprints, hashed email as alternate IDFA are prohibited.
~~~

**D3 — Android/CMP/SDK:**

~~~text
Android targetSdk 36 (fixture).
Android API33+: AD_ID normal permission needed for GAID.
Absent AD_ID -> GAID may be zeros.
UMP refresh not yet run -> canRequestAds not ready.
Another scenario: UMP canRequestAds=true,
but app ad_attribution purpose=DENIED.
Firebase Analytics collection default disabled in manifest,
but a previous runtime override may persist as true.
Account A consented in epoch=7; B logs in epoch=8.
~~~

**D4 — Cohort tổng hợp và data operations:**

~~~text
First launches: 1,000
Shown valid choice UI: 800
Ad-attribution purpose GRANTED among shown: 320
Of these 320, ATT AUTHORIZED: 240
Of 240 identity-attribution-eligible, 150 attributed
to a campaign in the synthetic sample.

Operational:
A / org-1 has order73, 18 MiB staged proof-73, op-73.
B / org-2 only order91, backend B→order73 = HTTP403.
Server must record <=1 BB-73 for op-73 despite retries.
For size: 1 MiB=1,048,576 bytes; chunk=256 KiB;
1 KiB=1,024 bytes.
~~~

**D5 — Consent/version changes:**

~~~text
User A gave analytics consent under privacy-v3.
Privacy-v4 adds a materially new purpose/vendor usage.
At app resume, OS ATT may have changed.
User can withdraw consent at any time.
Vendor SDK has an internal queue that may flush after reconnect.
No actual data deletion API result is supplied.
~~~

### 28.2. Hai mươi nhánh bài tập

| Nhánh | Input | Câu hỏi cần giải |
| --- | --- | --- |
| **P01 — D1** | Cold start consent UNKNOWN | Có được init AttributionSDK và đọc ID không? |
| **P02 — D1** | User chọn analytics GRANTED, ads DENIED | Bật SDK/capability nào? |
| **P03 — D2-X** | Purpose ad granted nhưng iOS ATT denied | Có được tracking/IDFA không? |
| **P04 — D2-Z** | ATT authorized nhưng purpose ad denied | Có được khởi tạo MMP identity tracking không? |
| **P05 — D2** | ATT restricted | Có thể prompt lại để ép Allow không? |
| **P06 — D2** | ATT notDetermined, user chưa quyết định purpose | Nên hiện system prompt và khởi tạo SDK lúc nào? |
| **P07 — D2** | MMP đề nghị SHA256(email) thay IDFA sau ATT deny | Có chấp nhận không? |
| **P08 — D2** | Đo cài đặt qua AdAttributionKit postbacks | Có bắt buộc ATT prompt cho API này không? |
| **P09 — D3** | Android API33+, thiếu `AD_ID` | GAID có thể ra gì và có được fingerprint không? |
| **P10 — D3** | Device không có Play services | Có nên crash hoặc tạo persistent substitute? |
| **P11 — D3** | UMP `canRequestAds=true`, app ad purpose denied | Có được bật advertising identity/MMP không? |
| **P12 — D3** | Firebase manifest collection false nhưng runtime true persisted | Hậu kiểm cold-start nên làm gì? |
| **P13 — D1/D3** | Firebase analytics tắt nhưng MMP tự gửi first-open | Kết luận PASS/FAIL và hướng xử lý? |
| **P14 — D5** | User revoke, SDK queue 20 event sẽ flush khi reconnect | Chặn theo thứ tự nào và có backfill không? |
| **P15 — D5** | A grant theo v3, v4 thêm purpose/vendor materially different | Có tự kế thừa grant v3 không? |
| **P16 — D3** | A epoch7 logout, B epoch8 chưa consent | Xử lý callback/events/user ID của A thế nào? |
| **P17 — D4** | 320 consent grant / 800 shown | Tỷ lệ grant đúng? |
| **P18 — D4** | 240 ATT authorized trong 320 grant, total launches 1.000 | Conditional ATT % và eligible/all %? |
| **P19 — D4** | 150 attributed trong 240 eligible | Tỷ lệ eligible attribution và có được suy tổng population không? |
| **P20 — D4** | A giữ proof18MiB, upload chunk256KiB, ACK lost | Số bytes/chunks, side effect và hành vi khi user từ chối ads? |

### 28.3. Bài nộp mở rộng

1. Lập inventory SDK/permission/auto-init cho Android và iOS, ghi dependency version và recipient domains.
2. Viết privacy purpose catalog, data minimization và legal basis review, không trộn analytics/ad purposes.
3. Tạo UI consent không tick sẵn, deny thuận tiện và privacy options dễ mở lại.
4. Ghi record consent có `subject`, purpose, policy version, notice version, timestamp và evidence ID opaque.
5. Vẽ state machine app startup cho consent unknown/denied/granted và ATT các trạng thái.
6. Thêm default-disabled Google/Firebase config cho Android Manifest và iOS Info.plist, kiểm actual packaged values.
7. Audit Android `ContentProvider`, AndroidX Startup và MMP auto-init.
8. Audit Swift/Obj-C SDK initialization/`AppDelegate`/SwiftUI lifecycle và nested app extensions.
9. Implement Kotlin pure gate và JUnit cho subject/epoch/purpose, ATT/AD_ID abstraction.
10. Implement Swift gate và XCTest cho ATT/consent/v3→v4 unknown.
11. Viết UMP refresh và privacy options flow theo SDK version đang dùng.
12. Viết Firebase Consent Mode mapping đúng bốn types, test analytics-only không tự bật ads.
13. Tạo test proxy/network cold start and delayed flush sau reconnect, lưu trace redacted.
14. Tạo flow revoke: block enqueue, vendor stop, clear queue, deletion workflow.
15. Test shared device A→B không reuse consent/userId hoặc gửi event cũ.
16. Test app offline/no consent vẫn stage proof18MiB và sync theo backend auth.
17. Test backend B→order73=403, `op-73` retry one `BB-73` side effect.
18. Viết dashboard tách grant/show, ATT/grant và eligible/all, ghi unknown attribution.
19. Chọn AdAttributionKit/aggregate campaign measurement không dùng fingerprint.
20. Chuẩn bị GO/NO_GO evidence packet cho iOS/Android Release: default settings, SDK review, OS/physical matrix, consent, payload, deletion và owner sign-off.

### 28.4. Đáp án từng nhánh

| Nhánh | Đáp án |
| --- | --- |
| **P01** | **Không**; unknown ⇒ optional SDK/ID reads OFF, core business hoạt động |
| **P02** | Chỉ bật analytics SDK đúng scope nếu approved, ad attribution/personalization OFF |
| **P03** | **Không** IDFA/cross-company tracking; cần Apple ATT authorized, dùng aggregate methods nếu lawful |
| **P04** | **Không**; ATT authorized không thay purpose consent denied |
| **P05** | **Không**; restricted/denied không được lách hoặc ép user |
| **P06** | Giữ gate đóng; chỉ prompt ATT khi tracking purpose cần, UI active, có disclosure; không init MMP sớm |
| **P07** | **Không**; hashed email không là giải pháp hợp lệ thay IDFA để track sau ATT deny |
| **P08** | **Không** chỉ vì dùng AdAttributionKit; vẫn tuân policy privacy cho data khác |
| **P09** | GAID có thể là **chuỗi toàn số 0**; không fingerprint re-link |
| **P10** | Không crash; degrade sang non-identity/aggregate, không tạo stable substitute |
| **P11** | **Không**; UMP permission gate khác với purpose consent app |
| **P12** | Kiểm runtime persisted override và packaged defaults, chặn tự động trước collection, test network |
| **P13** | **FAIL_TRACKING_BEFORE_CONSENT**; audit MMP auto-init/vendor config, fix hoặc không tích hợp |
| **P14** | Close gate + epoch trước, disable SDK, purge queue, vendor retention/deletion; **không backfill** |
| **P15** | **Không**; purpose/vendor mới cần đánh giá lại, unknown⇒OFF |
| **P16** | Block callback A epoch7, detach/purge SDK identity/queue A; B phải chọn riêng; giữ operational proof A |
| **P17** | `320/800 = 40%` trong nhóm đã thấy UI |
| **P18** | `240/320 = 75%` (conditional); `240/1000 = 24%` (all launches) |
| **P19** | `150/240 = 62,5%` trong eligible, **không** suy true attribution rate toàn population |
| **P20** | **18.874.368 bytes**, `18×1024/256 = 72 chunks`; ≤1 `BB-73` và core proof vẫn hoạt động dù ads denied |

### 28.5. Rubric

- **Consent/ATT/AD_ID/UMP và privacy basis (30%)**: không nhầm OS permission với purpose/legal consent.
- **SDK bootstrap/record/revocation và đúng account scope (30%)**: fail-closed, no early IDs, stop queues/epoch.
- **Android/iOS engineering/tests (25%)**: packaging defaults, unit tests, physical/network verification.
- **Metrics và core correctness (15%)**: 40%,75%,24%,62,5%, 18MiB/72 chunks, 1 receipt, không suy population.

Bài đạt khi người học có thể chứng minh **không thu định danh trước permission**, không coi ATT hoặc UMP thay mọi consent, và vẫn bảo vệ dữ liệu/offline flows của người dùng dù họ chọn từ chối marketing.

## 29. Runbook phát hành consent-first analytics và xử lý sự cố tracking

### 29.1. Hai mươi bước chuẩn bị release

1. **Xác định mục đích xử lý:** analytics first-party, ad attribution, ad personalization, diagnostics và operational; pháp lý/privacy phê duyệt cơ sở/region.
2. **Lập SDK inventory:** tất cả Android/iOS native, cross-platform wrappers, mediation, app extensions, WebViews, transitive dependencies.
3. **Thẩm định vendor:** SDK gửi gì, startup auto-init, IDFA/GAID/app IDs, ad networks, data retention, purge/revoke API và chính sách fingerprint.
4. **Lập data flow diagram:** nguồn dữ liệu, purpose, recipients, destinations, expiry, lawful basis, API ownership.
5. **Chọn UI consent đúng:** notice rõ, granular choices, deny/withdraw dễ như grant, không gate core business.
6. **Thiết kế state model:** Unknown/Denied/Granted/Revoking/Expired, subject/epoch/policy version/OS status.
7. **Đóng gói default OFF Android:** Google Analytics collection flag và bốn consent mode default denied nếu dùng Firebase; audit final merged manifest, providers và AD_ID.
8. **Đóng gói default OFF iOS:** Info.plist Firebase flags nếu dùng, ATT usage description khi tracking, kiểm final app privacy manifests.
9. **Tắt auto-init SDK không cho phép:** không để SDK MMP/ads tạo ID khi consent loading, hoặc thay vendor không kiểm soát.
10. **Khởi động app essential-only:** auth/orders/proof không phụ thuộc SDK marketing, không đợi marketing cho phép để hiển thị delivery flows.
11. **Load stored consent:** subject A/B/guest, purposes, policy version/expiry, provenance; Unknown ⇒ OFF.
12. **Kiểm OS/platform:** ATT status iOS, AD_ID/GAID availability Android, UMP/CMP applicability và current legal requirements.
13. **Chỉ khởi tạo/enable SDK đủ điều kiện:** đúng purpose, SDK version và recipient; không tự bật ad fields khi analytics-only.
14. **Bảo vệ event queue:** validate trước enqueue và trước send, subject+epoch, không lưu pre-consent identity events để upload muộn.
15. **Xử lý revoke:** gate close/increment epoch, stop/disable SDK, purge queued events, unlink vendor ID, fulfill data deletion/retention requests.
16. **Xử lý logout/switch user:** không reuse A's consent hoặc SDK user ID cho B; operational proof A vẫn riêng tư và bền.
17. **Chạy unit tests:** Kotlin/JUnit và Swift/XCTest cho purpose/ATT/AD_ID/subject/policy/revoke.
18. **Chạy device/network tests:** fresh install/cold start, iOS ATT denied, Android GAID zeros, UMP error, background/reconnect, A→B và policy v3→v4.
19. **Verify release artifact/compliance:** final plist/manifest, Apple privacy manifest/Data Safety, App Store/Play SDK policies, SDK privacy disclosures.
20. **Approve/monitor:** security/privacy/mobile/growth/QA sign-off, zero unauthorized tracking, observation by app version/SDK/OS, disable/rollback capability.

### 29.2. Checklist có thể audit

- [ ] User-facing consent notice có purpose/recipient/type/withdrawal information đúng và đã review.
- [ ] Không checkbox opt-in preselected; denial không làm hỏng login/proof/upload/order.
- [ ] `analytics`, `ad_attribution`, `ad_personalization` được lưu/chọn riêng, không một Boolean `all=true` mập mờ.
- [ ] Consent storage có subject scope, policy version và evidence, không lưu thêm stable marketing ID để audit.
- [ ] Unknown/loading/expired/restricted/denied đều **OFF** đối với optional tracking.
- [ ] iOS ATT `notDetermined` không đọc IDFA; `denied/restricted` không IDFA/cross-company tracking.
- [ ] Không fingerprint/IDFV/hashed email thay IDFA khi ATT denied.
- [ ] ATT authorized nhưng purpose denied vẫn OFF; ATTrackingManager không thay legal consent.
- [ ] Android API33+ `AD_ID` chỉ có khi app dùng GAID hợp lệ, merged manifest/third-party SDK permissions đã audit.
- [ ] GAID zero/reset/no Play services xử lý an toàn; không cố khôi phục cũ.
- [ ] UMP refresh mỗi launch khi dùng Google ads; `canRequestAds` và privacy options đúng API/SDK version.
- [ ] Firebase Consent Mode bốn types mapping chính xác, không grant ad_user_data từ analytics-only.
- [ ] Android `firebase_analytics_collection_enabled=false` trong final manifest và SDK auto providers audited.
- [ ] iOS `FIREBASE_ANALYTICS_COLLECTION_ENABLED=false` trong final Info.plist, tracked usage description hợp lệ nếu cần ATT.
- [ ] Persisted runtime overrides được xét khi app cold-start/logout/consent revoked.
- [ ] SDKs khác Firebase (MMP, Crashlytics, Ads, web pixels) có controls riêng; không giả một flag che mọi SDK.
- [ ] Cold-start network test chứng minh không có optional identifier read/request trước user consent.
- [ ] Deferred event queue không upload dữ liệu pre-consent sau khi user cuối cùng grant.
- [ ] Consent revocation block new events first, clear queues và vendor deletion requests theo policy.
- [ ] Logout A/login B: không carry consent identity/events A sang B; event epoch guard.
- [ ] Offline operational outbox của A không bị xóa do analytics denied, `proof-73` vẫn bền.
- [ ] Backend B `GET /orders/73` 403 và `op-73` chỉ có ≤1 `BB-73`.
- [ ] SDK event schemas không chứa token, proof bytes, order ID, tenant identity, precise GPS.
- [ ] Privacy-preserving attribution được dùng đúng Apple docs, không tạo re-identification join.
- [ ] Metrics có denominator đúng: shown/granted/ATT authorized/eligible/attributed, `unknown` không gán organic bừa.
- [ ] Privacy manifests/App Privacy và Google Play Data safety mô tả actual third-party behavior.
- [ ] SDK upgrades chạy lại auto-init/network/leak tests, không dựa vào kết quả version cũ.
- [ ] Mỗi required QA có build/OS/device/network trace và status PASS/FAIL/NOT_RUN được xác thực.
- [ ] Chưa chạy actual SDK/device test thì report vẫn **NOT_RUN**, không nhận READY.
- [ ] Dữ liệu user đã gửi trước revoke có cơ chế retention/deletion và vendor acknowledgment theo nghĩa vụ.
- [ ] QA content học thuật STEP6 chưa được thực hiện bởi Worker, không đánh đồng local Markdown write với phát hành.

### 29.3. Anti-pattern và hậu quả

| Anti-pattern | Rủi ro | Hành động đúng |
| --- | --- | --- |
| `FirebaseApp.configure()` rồi sau đó mới xin consent | Một số SDK đã auto-start | Package defaults OFF + SDK inventory/gating |
| Android `Application.onCreate` disable mà provider init trước | Chặn quá muộn | Audit manifest/provider and dependency defaults |
| iOS `AppDelegate` gọi MMP before ATT | ID/network pre-consent | Manual SDK start after complete gate |
| Chỉ không gọi `logEvent` | SDK vẫn tự gửi first-open/install | Network and identifier API audit |
| Chỉ set Google consent denied | SDK khác vẫn gửi | Adapter-by-adapter control/test |
| Checkbox “Allow all” mặc định tick | Consent không tự nguyện/không granular | Explicit affirmative choice |
| Không có nút từ chối, muốn dùng app phải accept ads | Dark pattern/platform compliance fail | Core UX không phụ thuộc tracking |
| ATT denied → dùng hashed email/fingerprint | Lách Apple tracking rules | No cross-company tracking, aggregate APIs |
| Android AD_ID normal permission = user consent | Nhầm OS technical với legal permission | Check purpose/legal/CMP first |
| UMP canRequestAds true = all ad purposes grant | Nhầm UMP status với business policy | Separate app gate and SDK contract |
| Analytics granted → ad_user_data granted | Purpose creep | Four independent consent types |
| Consent v3 grant tự cho purpose mới v4 | Vượt phạm vi đã đồng ý | Re-evaluate/ask when material |
| A consent on shared device → B same permission | Cross-user data leakage | Subject-scoped record and SDK ID reset |
| User revoke, SDK queue flush upon reconnect | Vi phạm withdrawal | Gate close and purge pending |
| Local SDK disabled = backend/vender data erased | Sai về deletion | Vendor/API deletion workflow |
| Offline session can't get CMP update → auto grant | Consent staleness | Fail-closed policy |
| GAID zeros → treat as stable user ID | Gộp nhiều users vào zero ID | Treat absent, no synthetic substitute |
| App ID anonymous ⇒ not personal data | SDK IDs có thể link user | Data classification and retention |
| Attribution event chứa order73/proof bytes | Privacy breach | Strict event schema/allowlist |
| 150 of 240 attributed ⇒ 62,5% toàn installs | Selection bias | Label measured eligible cohort |
| Unattributed = organic | Sai nguồn chiến dịch | Unknown/aggregate postbacks |
| Unit gate PASS nhưng MMP auto sends | Không đo real network | Cold install/device traces |
| QA disabled network ⇒ thấy 0 packets ⇒ PASS | SDK có thể flush later | Reconnect/background/force stop |
| Sửa bug SDK bằng xóa outbox | Mất 18 MiB chứng từ | Separate marketing and operational storage |
| App release privacy strings đầy đủ nhưng SDK thực gửi PII | Disclosure không thay behavior | Real payload/vendor network audit |

### 29.4. Báo cáo release giả định (toàn bộ tests chưa chạy)

~~~yaml
lesson: "Delivery consent-first attribution"
status: "TRAINING_FIXTURE"
platforms: ["iOS", "Android"]
sourceRevision: "NOT_CAPTURED"
sdkInventorySha256: "NOT_CAPTURED"
privacyPolicyVersion: "privacy-v3"
defaultOptionalCollectionDisabled: "NOT_VERIFIED"
androidMergedAdIdPermissionReviewed: "NOT_RUN"
firebaseAndroidManifestDefaults: "NOT_RUN"
firebaseIosInfoPlistDefaults: "NOT_RUN"
iosAttDeniedNetworkNoTracking: "NOT_RUN"
iosAttAuthorizedPurposeDenied: "NOT_RUN"
androidGaidZeroNoFallback: "NOT_RUN"
umpConsentUpdateAndOptions: "NOT_RUN"
coldStartVendorAutoInitAudit: "NOT_RUN"
sdkAnalyticsOnlyNoAdUserData: "NOT_RUN"
revocationStopsAndPurgesQueue: "NOT_RUN"
accountAtoBNoIdentityLeak: "NOT_RUN"
proof18MiBOfflineStillWorks: "NOT_RUN"
backendBOrder73Forbidden: "NOT_RUN"
op73AtMostOneReceipt: "NOT_RUN"
privacyManifestAndDataSafetyReviewed: "NOT_RUN"
deviceNetworkTraceReference: "NOT_CAPTURED"
approvals: []
decision: "NO_GO_UNTIL_EVIDENCE"
~~~

Đây là **mẫu minh họa**, không phải CI run, không thể dùng để báo SDK đã tuân privacy. Khi thực thi, thu status từ test logs/trusted CI outputs, không sửa `NOT_RUN` thành PASS bằng tay; giữ identifiers/test traces được redact. Các fail P0/required checks hoặc vendor còn auto-send trước consent buộc **NO_GO**.

### 29.5. Incident runbook: phát hiện vendor gửi first-open trước dialog

~~~text
INCIDENT: Identity-level request before user choice, build X.

1. Contain: disable optional vendor feature remotely where safe;
   protected local defaults must still block on next launch.
2. Record actual build/SDK version, OS, timestamp, endpoint,
   affected purpose and whether identifier was included.
3. Do not record raw IDFA/GAID/token/proof in tickets.
4. Confirm app purpose/ATT status when request was emitted.
5. Trace auto-init: Android provider / iOS initialization /
   mediation adapter / WebView/deep-link vendor path.
6. Patch package defaults or remove/replace SDK if required.
7. Audit consent history and affected cohort; follow privacy
   breach notification/deletion/retention policies as relevant.
8. Build new candidate; run no-consent/revoke/network matrix.
9. Preserve operational outbox and backend authorization.
10. Ship only with privacy/security approval and monitor.
~~~

**Nếu vendor không hỗ trợ ngăn dữ liệu trước consent hoặc xử lý deletion/retention theo nghĩa vụ của tổ chức, giải pháp có thể là không dùng vendor đó cho luồng này.** Đừng đánh đổi quyền của người dùng lấy cải thiện tracking coverage.

## 30. Nguồn chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Apple: ATT, privacy và đo attribution bảo vệ cá nhân

- Apple Developer — [AppTrackingTransparency framework](https://developer.apple.com/documentation/apptrackingtransparency): `ATTrackingManager`, `trackingAuthorizationStatus`, `requestTrackingAuthorization` và `NSUserTrackingUsageDescription`.
- Apple Developer — [User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): định nghĩa tracking, IDFA, không gate core app, không fingerprint hoặc dùng hashed email thay IDFA khi ATT denied.
- Apple Developer — [AdAttributionKit](https://developer.apple.com/documentation/adattributionkit): privacy-preserving attribution với signed postbacks, coarse conversions và các bên tham gia.
- Apple Developer — [Ad attribution on the App Store](https://developer.apple.com/app-store/ad-attribution/): AdAttributionKit không yêu cầu ATT prompt cho riêng API này, không đồng nghĩa mọi tracking SDK được miễn ATT.
- Apple Developer — [Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files): `PrivacyInfo.xcprivacy` cho data collected/tracking/SDK/required reasons.
- Apple Developer — [Describing use of required reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api): prohibited fingerprinting và cách khai approved purposes.
- Apple Developer — [App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/): App Store disclosure về data thu và chia sẻ, bao gồm vendor SDK.
- Apple Developer — [Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/): privacy manifests/signatures của SDK được liệt kê, không tự suy một SDK luôn compliant.
- Apple Developer — [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): quyền riêng tư, tracking, disclosure và quyền của user.
- Apple Developer — [AdSupport](https://developer.apple.com/documentation/adsupport): advertising ID phải dùng theo điều kiện ATT/purpose/platform.

### 30.2. Android, Google Play, UMP và Firebase

- Android Developers — [Android 13 behavior changes](https://developer.android.com/about/versions/13/behavior-changes-13): normal permission `com.google.android.gms.permission.AD_ID` khi target API33+, GAID zero nếu không khai.
- Google Play — [Advertising ID policy](https://support.google.com/googleplay/android-developer/answer/6048248): reset/delete Advertising ID, SDK AAR manifest permissions và restrictions persistent identifiers.
- Google Play — [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): disclosure, consent và data collected by app/third-party SDKs.
- Google Play — [SDK requirements](https://support.google.com/googleplay/android-developer/answer/13323374): trách nhiệm nhà phát triển khi SDK collects data by default, yêu cầu chính sách.
- Android Developers — [Manage manifest files](https://developer.android.com/build/manage-manifests): kiểm manifest merger và quyền bị library thêm.
- Android Developers — [AndroidX App Startup](https://developer.android.com/topic/libraries/app-startup): startup initializers và khai báo auto init.
- Firebase — [Configure Android Analytics data collection](https://firebase.google.com/docs/analytics/android/configure-data-collection): `firebase_analytics_collection_enabled`, runtime `setAnalyticsCollectionEnabled`, default behavior.
- Firebase — [Configure iOS Analytics data collection](https://firebase.google.com/docs/analytics/ios/configure-data-collection): `FIREBASE_ANALYTICS_COLLECTION_ENABLED` và persisted runtime control.
- Firebase — [FirebaseAnalytics.ConsentType](https://firebase.google.com/docs/reference/android/com/google/firebase/analytics/FirebaseAnalytics.ConsentType): bốn types `ANALYTICS_STORAGE`, `AD_STORAGE`, `AD_USER_DATA`, `AD_PERSONALIZATION`.
- Google for Developers — [Set up consent mode for apps](https://developers.google.com/tag-platform/security/guides/app-consent): basic/advanced setup, default consent, status update và collection controls.
- Google for Developers — [UMP Android (AdMob)](https://developers.google.com/admob/android/privacy): update consent information at launch, form, privacy options và `canRequestAds`.
- Google for Developers — [UMP iOS (AdMob)](https://developers.google.com/admob/ios/privacy): privacy flow, request update and `canRequestAds`.
- Google for Developers — [UMP iOS SDK reference](https://developers.google.com/ad-manager/mobile-ads-sdk/ios/privacy/api/reference/Classes/UMPConsentInformation): main-thread requirements và API semantics.

### 30.3. Pháp lý về consent và quyền rút lại

- European Commission — [Legal grounds, consent and withdrawal](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/legal-grounds-processing-data_en): freely given, informed, specific, affirmative và dễ withdrawal.
- European Commission — [Information for individuals](https://commission.europa.eu/law/law-topic/data-protection/information-individuals_en): nội dung thông báo, data controller, purposes và quyền.
- EUR-Lex — [GDPR Regulation (EU) 2016/679, Article 7](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng): điều kiện đồng ý, khả năng rút và minh bạch.
- EDPB — [Guidelines on consent](https://www.edpb.europa.eu/): hướng dẫn chính thức về consent valid/granular, kiểm version mới nhất trước khi áp dụng.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): threat model SDK, data storage, network validation và privacy engineering.

**Cập nhật theo thời điểm:** Các tài liệu này đã được đối chiếu vào **15/12/2026**. SDK APIs, Apple policies, Android SDK versions, Firebase/UMP controls và luật khu vực có thể thay đổi. Bài dùng fixture pháp lý nghiêm ngặt (optional marketing analytics chỉ khi explicit consent). Với sản phẩm thật phải kiểm **SDK version đang tích hợp, quyền và chính sách địa phương, sự chấp thuận của privacy/legal owner**. Một link tài liệu không thay actual device/network testing.

### 30.4. Hai mươi câu hỏi tự kiểm

1. Vì sao consent prompt sau SDK auto-init có thể quá muộn?
2. Thế nào là khác biệt giữa SDK linked, initialized, collection enabled và network transmitted?
3. Tại sao `analytics`, `ad_attribution` và `ad_personalization` nên tách riêng?
4. iOS ATT authorization status gồm bốn trạng thái nào?
5. ATT authorized có tự nghĩa user cho phép mọi purpose ad attribution không?
6. Người dùng iOS denied ATT, có được gửi hashed email cho MMP để thay IDFA không?
7. AdAttributionKit có cần ATT prompt cho riêng API này không, còn SDK tracking khác thì sao?
8. Android AD_ID permission là quyền runtime consent hay normal manifest permission?
9. Tại sao Android GAID zero không được dùng làm ID của mọi users?
10. UMP `canRequestAds=true` có nghĩa `ad_personalization=true` không?
11. Bốn types của Google Consent Mode v2 là gì?
12. Firebase Android/iOS dùng packaged defaults nào để tạm tắt Analytics trước consent?
13. Vì sao `setAnalyticsCollectionEnabled(false)` sau khởi tạo chưa đủ chứng minh zero data?
14. Có thể lưu `consentGranted` một lần cho cả thiết bị dùng chung A/B không?
15. Tại sao event phải được check lại lúc gửi sau lúc enqueue?
16. Khi revoke, điều gì cần làm với queued SDK events và data đã gửi trước đó?
17. Khi không đo được attribution per-user, có nên gán toàn bộ unknown thành organic?
18. Trong cohort 800 shown, 320 granted, 240 ATT authorized, các tỷ lệ tương ứng là bao nhiêu?
19. Nếu 150/240 có attribution, có suy kết quả chiến dịch cho cả 1.000 users không?
20. User từ chối ads có được tiếp tục stage proof18MiB và sync `op-73` không?

**Đáp án tự đối chiếu:** (1) auto-init có thể tạo ID/gửi first-open trước prompt; (2) bốn tầng khác nhau cần audit; (3) purpose/legal basis/recipient khác; (4) notDetermined/authorized/denied/restricted; (5) không; (6) không theo Apple anti-fingerprinting/tracking rules; (7) không cho AdAttributionKit riêng, có tracking khác vẫn ATT; (8) normal permission `AD_ID` Android target API33+; (9) all-zero/absent không là user ID; (10) không; (11) analytics_storage/ad_storage/ad_user_data/ad_personalization; (12) Android `firebase_analytics_collection_enabled=false`, iOS `FIREBASE_ANALYTICS_COLLECTION_ENABLED=NO`, kiểm additional consent defaults; (13) SDK có thể gửi/tạo ID trước khi disable và vendor khác không bị tác động; (14) không, subject-scoped consent; (15) revoke/account switch/race; (16) đóng gate, dừng/purge queue, vendor deletion/retention workflow; (17) không, giữ Unknown/privacy-limited; (18) 320/800=40%, 240/320=75%, 240/1000=24%; (19) không, 150/240=62,5% ở eligible group có selection bias; (20) **có**, operational service và backend auth là luồng riêng.

### 30.5. Tám nguyên tắc mang đi làm

1. **Định nghĩa dữ liệu/purpose trước SDK**: không gắn marketing SDK rồi mới quyết định pháp lý.
2. **Packaged default-disabled + no auto-init**: startup integrity quan trọng hơn bật/tắt UI sau khi app chạy.
3. **Purpose consent, iOS ATT, Android AD_ID và UMP là các cổng khác nhau**, không cổng nào thay toàn bộ cổng còn lại.
4. **Unknown/expired/revoking = OFF**; event cần subject/epoch check tại enqueue và send.
5. **Không fingerprint hoặc dùng hashed ID lách lựa chọn của user**; dùng aggregate attribution hợp lệ.
6. **Rút consent phải thực sự chặn SDK/queue và xử lý data đã thu**, không chỉ đổi một Boolean.
7. **Cốt lõi vận hành vẫn đúng khi ads denied**: A proof18MiB, B không thấy A, server one `BB-73` cho `op-73`.
8. **Chỉ báo PASS từ actual release/device/network evidence** và inventory đủ SDK, không chỉ unit tests của app.

**Kết luận:** Bài **“Áp dụng consent và trạng thái cho phép theo dõi trước khi khởi tạo SDK hoặc thu thập định danh phục vụ attribution”** đặt quyền riêng tư vào **kiến trúc khởi động**: audit mọi SDK có thể auto-init, chặn optional data collection ngay trong final package, load consent đúng purpose/subject/policy version, kiểm ATT/Android ID/UMP theo hoạt động liên quan, rồi mới cấu hình SDK và cho phép event/identifier được xử lý. Nếu người dùng từ chối, hệ thống vẫn giao hàng, lưu và đồng bộ chứng từ an toàn; marketing chuyển sang phép đo tổng hợp phù hợp thay vì fingerprint. Khi user revoke hoặc A→B chuyển tài khoản, gate và event epoch bảo vệ không gửi lại dữ liệu cũ, còn vendor deletion/retention phải được xử lý riêng. Những điểm đó cần được kiểm trên **binary release thật** bằng cold-start/network tests, không dừng ở unit tests hoặc khẩu hiệu compliance.

**Phạm vi thực hiện:** Tài liệu này là **một bài Markdown đào tạo** với ví dụ Kotlin/Swift/XCTest/JUnit, bảng chính sách, kế hoạch test và bài tập. **Chưa chạy actual Android/iOS SDK, không thu identifier thật, không chạy physical device/network tracing, không gửi data tới Firebase/MMP/UMP, không phát hành ứng dụng và chưa thực hiện QA học thuật STEP 6.**

