# Xử lý phiên bản quá cũ và trải nghiệm yêu cầu cập nhật

## 1. Vì sao “cần cập nhật” là vấn đề tương thích, dữ liệu và trải nghiệm?

Một ứng dụng di động đã phát hành có thể tồn tại trên thiết bị người dùng nhiều tháng, thậm chí nhiều năm. Trong thời gian đó API, cơ sở dữ liệu, quyền hệ điều hành, SDK bảo mật và hợp đồng backend có thể thay đổi. Phiên bản cũ không nhất thiết lập tức sai: có khi chỉ thiếu một tính năng mới, có khi giao thức đã ngừng tương thích, hoặc có lỗ hổng bảo mật không thể tiếp tục cho phép thao tác mạng. Một màn hình “Bắt buộc cập nhật” được triển khai sơ sài có thể biến một lỗi tương thích thành **mất quyền truy cập dữ liệu ngoại tuyến**, kẹt người dùng vì store chưa có bản mới, hoặc vòng lặp yêu cầu cập nhật vô hạn.

Bài **“Xử lý phiên bản quá cũ và trải nghiệm yêu cầu cập nhật”** thuộc chương **“Bảo trì và nâng cấp”**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, làm việc với vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, và đánh giá giải pháp đa nền tảng. Trọng tâm là **chính sách vòng đời phiên bản** và **UX an toàn**, không chỉ cách mở một đường dẫn Google Play hay App Store.

### 1.1. Fixture Delivery dùng xuyên suốt

Delivery cho nhân viên giao hàng quản lý đơn và chứng từ:

- Tài khoản **A** thuộc tenant `org-1`, có đơn **73** và ảnh chứng từ `proof-73` dung lượng **18 MiB = 18.874.368 byte**, staged ngoại tuyến bằng operation `op-73`.
- Tài khoản **B** thuộc tenant `org-2` chỉ có đơn **91**. Khi A đăng xuất và B đăng nhập, ứng dụng không được hiển thị hay đồng bộ chứng từ A trong phiên B.
- Nếu client retry `op-73` sau khi server đã commit nhưng ACK mất, backend vẫn tạo **tối đa một receipt `BB-73`**.
- Hai nền tảng được xây từ nguồn dự án tương ứng: Android `applicationId=com.example.delivery` và iOS `bundleId=com.example.delivery`. Các số build **được chọn trùng nhau trong fixture để dễ học**, không có nghĩa hai store dùng chung hệ đếm.
- Dùng **Android `versionCode=420`** hoặc **iOS `CFBundleVersion="420"`** làm ứng dụng đang cài; tên người dùng thấy là **2.4.0**. Backend trả phiên bản tối thiểu có thể thao tác online **421**, phiên bản nên nâng **423** và phiên bản mới nhất dành cho cohort này **424**.
- Release 421+ đã được phân phối cho cohort **có OS/thiết bị/tài khoản được hỗ trợ** trong nhánh thông thường. Những nhánh thử về store chưa có bản mới, OS không đủ, offline hoặc phân phối chưa hoàn tất được xét **riêng**, không gộp với nhánh thông thường.

Các số và release IDs là **dữ kiện giảng dạy giả định**, không phải release thật. Với Android/iOS thực tế phải kiểm phân phối, package/bundle ID, platform, channel, OS requirements và số build lấy từ app đã cài.

### 1.2. Mục tiêu học tập

Sau bài, học viên có thể:

1. Phân biệt **bản mới có sẵn**, **nên nâng**, **bắt buộc nâng do mất tương thích**, và **không thể nâng lúc này**.
2. Giải thích quan hệ giữa `versionName/versionCode` trên Android và `CFBundleShortVersionString/CFBundleVersion` trên iOS, không dùng so sánh từ điển sai.
3. Thiết kế hợp đồng backend `minSupportedBuild`, `recommendedBuild`, `latestAvailableBuild` và giới hạn tính năng theo protocol/capability.
4. Xây máy trạng thái client khi online, offline, store unavailable, bị user hủy update, hoặc vừa cập nhật xong.
5. Biết khi nào dùng Google Play In-App Updates **flexible/immediate**, và khi nào chỉ nên mở trang app trong store.
6. Thiết kế trải nghiệm iOS dùng App Store link mà **không giả có API iOS cài/cưỡng chế binary update như Android Play Core**.
7. Bảo vệ chứng từ ngoại tuyến, session/account ownership, outbox và migration qua nâng cấp.
8. Lập kế hoạch rollout **phát hành binary trước → xác minh khả dụng → đổi minSupported sau**, có rollback và monitoring.
9. Viết unit tests Kotlin/Swift cho update policy, negative tests, backend compatibility/security gates.
10. Chẩn đoán các trường hợp **vòng lặp cập nhật**, phiên bản tối thiểu cao hơn bản trên store, unsupported OS và propagation delay.

## 2. Bốn khái niệm thường bị trộn vào một con số

| Khái niệm | Ý nghĩa | Quyết định liên quan |
| --- | --- | --- |
| **Installed build** | Binary thực sự cài trên thiết bị | Client runtime đang có API/schema nào |
| **Minimum supported build** | Binary thấp nhất được backend/chính sách cho phép thực hiện một nhóm tác vụ | Có chặn **network operations** không |
| **Recommended build** | Mức khuyến nghị (bảo mật, ổn định, UX) | Có banner/nonblocking prompt không |
| **Latest available build** | Bản mới nhất **thực sự tương thích và khả dụng cho cohort** | Nút cập nhật có dẫn tới bản đúng không |
| **Protocol/capability** | Khả năng giao tiếp API hoặc feature cụ thể | Có thể dùng fallback mà không nâng toàn app? |
| **Minimum OS of update** | OS thấp nhất mà binary mới cài được | Người dùng máy quá cũ có đường nâng hợp lệ không |
| **Distribution channel** | Play production/internal, App Store/TestFlight/MDM/enterprise | Store/update mechanism và quyền cập nhật |
| **App build rollout coverage** | Thiết bị/region/cohort nào thấy bản mới | Có được bật hard gate ngay không |

Nếu backend hỗ trợ API v1 và v2 đồng thời, không nhất thiết khóa **toàn bộ app** chỉ vì v2 đã ra. Nếu API v1 có lỗi làm lộ tenant A sang B, **chặn thao tác nguy hiểm phía server** và yêu cầu bản sửa cho các thao tác đó; một màn hình popup bên client cũ không tạo thành hàng rào bảo mật.

### 2.1. Không thể đồng nhất ba mức ngưỡng

Theo fixture cùng platform/channel:

~~~text
Installed:                build 420
Minimum supported online: build 421
Recommended:              build 423
Latest available:         build 424

420 < 421  → online action blocked; yêu cầu cập nhật
421–422    → online supported nhưng khuyên cập nhật 423+
423        → online supported, vẫn có bản 424 mới hơn
424        → online supported và là bản mới nhất
~~~

**Đây là cách đánh giá của sản phẩm, không phải quy tắc Google/Apple.** Có thể có nhiều đường migration/phân phối nên không được sử dụng những ngưỡng này ở phạm vi khác platform/channel/OS. Một branch `latest=420` nhưng `minimum=421` là **policy/rollout inconsistency**, không thể hiển thị “Cập nhật ngay” như thể người dùng có khả năng thực hiện.

## 3. Phân biệt bản có trong store với bản client có thể nhận được

**Đã upload bản 424** không đồng nghĩa **người dùng X có thể cài 424**:

- Google Play có internal/closed/production tracks, country/device targeting, staged rollout, app ownership/signing constraints; `AppUpdateManager` chỉ phản ánh thông tin cập nhật mà Play cho phép trong điều kiện đó.
- Apple App Store có review, trạng thái phát hành, khu vực, tối thiểu iOS/iPadOS version, device support, phased automatic updates và storefront propagation.
- TestFlight/enterprise/MDM được phân phối theo đường khác; link production store không nhất thiết cập nhật được binary từ kênh đó.
- Người dùng có thể chưa kết nối mạng, đang đăng nhập store bằng tài khoản khác, thiếu bộ nhớ, bị parental/MDM restriction hoặc OS quá cũ.
- Cấu hình backend policy có thể tới trước app build do CDN/config rollout; ngược lại store availability có thể tới trước backend migration.

Do đó:

> Chỉ chặn hoạt động cần binary mới khi có căn cứ an toàn; phải **xử lý rõ trường hợp không tìm thấy bản cập nhật khả dụng** và bảo toàn dữ liệu tại chỗ.

### 3.1. Hai lỗi đối nghịch

1. **Cho chạy quá lâu:** client420 tiếp tục gọi API đã bỏ kiểm owner, gửi dữ liệu sai schema và gây incident.
2. **Khóa quá sớm:** minSupported421 được bật khi cohort iOS17 chỉ cài được 420; tài khoản A còn proof18MiB và không có đường cập nhật. App không thể upload và người dùng bị kẹt.

Cả hai phải được quản lý bởi **compatibility contract, rollout sequencing và UX fallback**, không chỉ thêm chữ “Bắt buộc”.

## 4. Bản địa hóa thông điệp: “Cập nhật khuyến nghị” khác “Cập nhật bắt buộc”

| Trạng thái UX | Hành động chính | Hành động phụ | Những việc được phép |
| --- | --- | --- | --- |
| **Bản mới tùy chọn** | “Xem bản cập nhật” | “Để sau” | Toàn bộ chức năng vẫn tương thích |
| **Khuyến nghị mạnh** | “Cập nhật để ổn định hơn” | “Để sau” có giới hạn nhắc | Các API còn an toàn tiếp tục hoạt động |
| **Yêu cầu cập nhật cho thao tác online** | “Cập nhật ứng dụng” | “Thử lại”, “Trợ giúp” | Chỉ hành động không gây rủi ro theo policy |
| **Bản mới tạm thời chưa khả dụng** | “Kiểm tra lại” | “Liên hệ hỗ trợ” | Không tạo vòng lặp store; giữ dữ liệu local |
| **OS không hỗ trợ bản mới** | “Xem tùy chọn hỗ trợ thiết bị” | “Thông tin tương thích” | Offline read-only nếu được quyền, có lối hỗ trợ |
| **Không thể kiểm tra vì offline** | “Thử lại khi có mạng” | “Xem dữ liệu đã lưu” nếu an toàn | Chế độ offline theo quyền và policy đã xác minh |
| **Đang cài/update Play** | Tiến trình hệ thống hoặc “Khởi động lại” | Tùy flow chính thức | Không giả đã update khi chưa cài xong |

Một hard gate **không nên** chỉ có một nút “Cập nhật” dẫn tới trang trắng rồi quay lại gate y hệt. Phải giải thích **lý do thật** (tương thích/bảo mật), những dữ liệu đã lưu sẽ ra sao, người dùng có thể làm gì khi store không hoạt động, và có hỗ trợ để thoát tình huống bế tắc.

### 4.1. Mẫu lời nhắn

**Tùy chọn:** “Đã có phiên bản mới của Delivery với cải thiện tốc độ và độ ổn định. Bạn có thể cập nhật khi thuận tiện. Công việc hiện tại vẫn tiếp tục bình thường.”

**Bắt buộc:** “Phiên bản Delivery hiện tại không còn tương thích với dịch vụ đồng bộ. Vui lòng cập nhật để tiếp tục gửi chứng từ. Ảnh đã lưu trên thiết bị sẽ không bị xóa chỉ vì bạn chọn cập nhật.”

**Chưa có bản phù hợp:** “Hiện chưa tìm thấy phiên bản cập nhật tương thích cho thiết bị hoặc tài khoản phân phối này. Dữ liệu đã lưu vẫn được giữ theo chính sách. Bạn có thể thử lại hoặc liên hệ hỗ trợ.”

Thông điệp phải chính xác với cơ chế: **không hứa ảnh tuyệt đối không thể mất** nếu người dùng gỡ ứng dụng/xóa dữ liệu; cần nói “không xóa trong quy trình cập nhật bình thường” và có cảnh báo không tự gỡ cài đặt khi có pending proof.

## 5. Phiên bản Android và iOS: không so bằng chuỗi ký tự

### 5.1. Android

Android `versionName` là nhãn hiển thị (ví dụ `2.4.0`), `versionCode` là số định danh tăng cho build khi phát hành qua Play. Khi lấy metadata qua `PackageInfo`, `versionCode` kiểu `int` đã deprecated từ API28, nên có thể dùng `getLongVersionCode()` với kiểm API hoặc `PackageInfoCompat.getLongVersionCode` theo dependency. [Android: PackageInfo](https://developer.android.com/reference/android/content/pm/PackageInfo).

Ví dụ:

~~~text
versionName="2.4.0" có thể giống ở Android build420 và build421.
versionCode=420 < versionCode=421 (so sánh số hợp lệ trong cùng dòng sản phẩm).

Không dùng: "420".compareTo("39") => trả sai thứ tự số học.
Không dùng: versionName lexical "2.10.0" < "2.9.0".
~~~

Khi Android dynamic features và split APKs có metadata khác, **app-level versionCode** vẫn là phần nhận diện ứng dụng; API compatibility có thể phụ thuộc feature/API capabilities cụ thể, không chỉ version code.

### 5.2. iOS

`CFBundleShortVersionString` là chuỗi version hiển thị như `2.4.0`; `CFBundleVersion` xác định build iteration. Apple mô tả `CFBundleVersion` là chuỗi số có từ một đến ba thành phần phân cách dấu chấm (ví dụ `420`), khác `CFBundleShortVersionString`. [Apple: Bundle configuration](https://developer.apple.com/documentation/bundleresources/bundle-configuration).

Không tùy tiện chuyển `"1.2.10"` sang `Double` hoặc dùng lexical order. Với `CFBundleVersion="420"`, sản phẩm có thể parse thành các thành phần số nguyên khi policy xác định; nếu hãng dùng `"4.2.1"`, phải có comparator tuple có kiểm dạng và quy tắc cho build sequence.

**Không so sánh Android build420 với iOS build420 để kết luận ngang cấp tương thích.** Backend nên gửi policy riêng theo platform + distribution channel + cohort, hoặc sử dụng **protocol version/capability** chung thay vì áp một số build chung.

## 6. Tách chặn client UX và chặn giao thức tại server

Một màn hình client “Không tiếp tục khi quá cũ” không chặn được ứng dụng đã bị sửa, client cũ bỏ qua UI hoặc request gửi từ script. **Server là nguồn thẩm quyền cho quyền truy cập và an toàn dữ liệu**.

~~~mermaid
flowchart TD
    A["Client launch / foreground / protected action"]
    B["Đọc installed build, platform, channel, API capabilities"]
    C["Lấy compatibility policy qua HTTPS"]
    D{"Policy verified & usable?"}
    E["Áp dụng minimum/recommended/latest"]
    F{"Installed còn tương thích?"}
    G["ALLOW / OPTIONAL UPDATE"]
    H["REQUIRE_UPDATE for affected operations"]
    I["UNKNOWN / offline safe mode"]
    J["Store update flow & fallback"]
    K["Server vẫn kiểm capability + auth + schema"]
    A --> B --> C --> D
    D -->|No / offline| I
    D -->|Yes| E --> F
    F -->|Yes| G --> K
    F -->|No| H --> J
    H --> K
~~~

### 6.1. Điểm server phải thực thi

- Auth token/session scopes, tenant ownership và resource authorization **luôn** độc lập version.
- API/schema handshake: client tuyên bố platform/build/protocol capabilities; **không tin header version như chứng cứ danh tính** (client có thể giả); kiểm capability/request schema, quyền và deny unsafe operations.
- Khi giao thức cũ thực sự không còn an toàn: server trả một **error code nghiệp vụ có cấu trúc**, ví dụ `CLIENT_UPGRADE_REQUIRED`, kèm thông tin hỗ trợ; HTTP `426 Upgrade Required` có thể dùng theo hợp đồng nhưng **không mặc định mọi service/client đều hiểu 426**.
- Exempt/maintenance endpoints như `/compatibility`, `/help` hoặc download support phải khả dụng mà không mở lối tắt gọi thao tác cũ nguy hiểm.
- Với uploads idempotent `op-73`, server vẫn enforce unique operation key/tenant authorization ngay cả nếu client không có bản cập nhật.
- Không cho client quyết định tăng/giảm minSupportedBuild để vượt enforcement; config trên client chỉ dẫn UX và khả năng tương tác.

### 6.2. Capability negotiation giúp giảm forced updates không cần thiết

Một client420 có thể biết `proof-upload-v1`, client424 hỗ trợ thêm `proof-upload-v2`. Nếu backend duy trì v1 an toàn, server có thể tiếp tục nhận upload v1 cho một thời gian, song song nâng cấp tính năng v2. **Bắt buộc cập nhật** nên dựa trên nguy cơ/giao thức/cơ chế không thể backward-compatible, không phải cứ có release mới là khóa mọi phiên bản trước.

## 7. Hợp đồng compatibility policy từ backend

Một endpoint nhỏ, ổn định qua nhiều đời ứng dụng (ví dụ `GET /mobile/compatibility`) trả policy theo **platform, channel, region/cohort và protocol capabilities**. Tránh bắt ứng dụng quá cũ hiểu format mới lạ trước khi nó kịp hiển thị màn hình cập nhật. JSON minh họa cho **Android production, cohort đã có build424**:

~~~json
{
  "schemaVersion": 1,
  "policyRevision": "compat-2026-12-15-01",
  "platform": "android",
  "channel": "play-production",
  "minimumSupportedBuild": 421,
  "recommendedBuild": 423,
  "latestAvailableBuild": 424,
  "availabilityVerifiedForCohort": true,
  "reasonCode": "UNSAFE_OLD_UPLOAD_PROTOCOL",
  "requiredFor": ["proof.upload", "orders.write"],
  "supportUrl": "https://support.example.invalid/delivery-update",
  "storeListingUrl": "https://play.google.com/store/apps/details?id=com.example.delivery",
  "effectiveAt": "2026-12-16T03:00:00Z",
  "maxAgeSeconds": 3600
}
~~~

**Đây là fixture thiết kế**, không phải API tồn tại trên Internet. Các URL trong mẫu chỉ dùng để giải thích schema; domain `example.invalid` cố ý không dẫn tới dịch vụ thật. `latestAvailableBuild` mang ý nghĩa **đã xác minh đúng cohort**, không chỉ số cao nhất được upload vào một track bí mật. Một backend thực có thể trả OS/device eligibility, phased rollout policy, build ranges theo platform và nhiều feature requirements.

### 7.1. Kiểm schema và thứ tự ngưỡng

Client phải kiểm:
- `schemaVersion` mà client hiểu; nếu chưa biết → trạng thái `POLICY_UNSUPPORTED`, không tự nâng lên schema bất kỳ.
- `platform/channel` trùng phân phối của app đã cài; không lấy Android Play policy áp vào iOS TestFlight.
- Thứ tự `minimumSupportedBuild ≤ recommendedBuild ≤ latestAvailableBuild` **khi cả ba là cùng một tuyến phát hành**. Nếu có nhiều channels hỗ trợ ngoài production, đừng áp bất đẳng thức mù quáng cho toàn cầu.
- `availabilityVerifiedForCohort` là **tuyên bố từ backend về rollout**, chưa thay thế actual Google Play/App Store eligibility của thiết bị.
- `effectiveAt`/`maxAgeSeconds` dùng UTC với đồng hồ/timestamp của nguồn tin cậy; nếu đồng hồ thiết bị lệch, không được lợi dụng làm bảo mật.
- Store URL là **allowlisted HTTPS** theo app/bundle ID; không mở redirect bất kỳ từ response chưa xác minh.
- Reason code không chứa PII/token, có localization mapping; không hiển thị raw backend exception.

### 7.2. Đừng dùng policy JSON để tự bảo vệ server

Một client độc hại có thể tự gán build=424 hoặc xóa check. Server vẫn phải kiểm schema, capabilities, authentication, authorization và replay/idempotency. Header `X-App-Version: 424` chỉ là **telemetry/hint**, không phải bằng chứng thiết bị đang chạy binary424. Khi backend từ chối protocol cũ, response phải có error máy đọc được; UI cũng phải hiển thị hướng dẫn. Không coi một HTTP `401`/`403` auth failure là forced update nếu server không nói vậy.

## 8. Máy trạng thái quyết định cập nhật, tách policy khỏi store

Dùng một **pure reducer** cho chính sách, để test được độc lập Google Play và App Store APIs. Các input quan trọng:

- `installedBuild`; `minSupported`, `recommended`, `latestAvailable`.
- Chính sách có tin cậy và còn hiệu lực không; online/offline status.
- Store availability: `AVAILABLE`, `UNAVAILABLE`, `UNKNOWN`; **available** ở đây là ứng dụng thực sự có thể cập nhật trên thiết bị/cohort.
- Người dùng đang ở màn quan trọng, có staged/outbox chưa ACK không; ứng dụng có thể chuyển sang trạng thái an toàn không?
- Backend có phân biệt feature operation nào bị chặn không.

### 8.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Installed build + policy state"]
    B{"Policy hợp lệ và hiện hành?"}
    C["UNKNOWN_OFFLINE / SAFE_LOCAL"]
    D{"installed < minSupported?"}
    E{"Store update AVAILABLE?"}
    F["REQUIRE_UPDATE_AVAILABLE"]
    G["REQUIRE_UPDATE_UNAVAILABLE + Help/Retry"]
    H{"installed < recommended?"}
    I["RECOMMEND_UPDATE, dismissible"]
    J{"installed < latest?"}
    K["OPTIONAL_UPDATE"]
    L["UP_TO_DATE"]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Có| E
    E -->|Có| F
    E -->|Không/unknown| G
    D -->|Không| H
    H -->|Có| I
    H -->|Không| J
    J -->|Có| K
    J -->|Không| L
~~~

Một chính sách hợp lệ báo build thấp hơn minimum nhưng Play/Core trả update unavailable **không biến app thành phiên bản hợp lệ**. Đó là `REQUIRE_UPDATE_UNAVAILABLE`: tiếp tục chặn **những request không tương thích** theo server, nhưng hiển thị đường cứu hộ để không mắc kẹt.

### 8.2. Đừng biến offline thành “chắc chắn phải cập nhật”

Nếu không liên lạc được server, ứng dụng không biết policy đã đổi hay chưa. Có thể có **verified cached policy** trong thời gian sử dụng được, nhưng:
- Không coi cache đã hết hạn là một yêu cầu cập nhật mới.
- Không cho cache cũ tự mở quyền gọi endpoint mạng không an toàn: server vẫn thực thi.
- Offline local read-only cần kiểm quyền A/B cục bộ và dữ liệu nhạy cảm; sau logout của A không có quyền cho B xem proof A.
- Giữ metadata/outbox staged nếu người dùng chưa thể nâng cấp; không tự gửi stale protocol jobs khi mạng trở lại.
- Nên có nút “Thử lại” và trạng thái last check hợp lý, không tạo vòng lặp blocking splash.

## 9. Kotlin: policy engine thuần, có kết quả “không thể nâng lúc này”

Mẫu sau chỉ xử lý quyết định dựa trên đầu vào **đã parse và kiểm provenance**. Nó không gọi network/Play Core và không xác thực khả năng tương thích protocol của server.

~~~kotlin
enum class StoreAvailability {
    AVAILABLE, UNAVAILABLE, UNKNOWN
}

data class MobileVersionPolicy(
    val minSupported: Long,
    val recommended: Long,
    val latestForCohort: Long
) {
    init {
        require(minSupported >= 0L)
        require(minSupported <= recommended)
        require(recommended <= latestForCohort)
    }
}

sealed interface UpgradeDecision {
    data object UnknownPolicy : UpgradeDecision
    data object UpToDate : UpgradeDecision
    data object Optional : UpgradeDecision
    data object Recommend : UpgradeDecision
    data object RequireAvailable : UpgradeDecision
    data object RequireUnavailable : UpgradeDecision
}

fun decideUpgrade(
    installed: Long,
    policy: MobileVersionPolicy?,
    availability: StoreAvailability
): UpgradeDecision {
    require(installed >= 0L)
    if (policy == null) return UpgradeDecision.UnknownPolicy

    if (installed < policy.minSupported) {
        return if (availability == StoreAvailability.AVAILABLE) {
            UpgradeDecision.RequireAvailable
        } else {
            UpgradeDecision.RequireUnavailable
        }
    }
    if (installed < policy.recommended) {
        return UpgradeDecision.Recommend
    }
    if (installed < policy.latestForCohort) {
        return UpgradeDecision.Optional
    }
    return UpgradeDecision.UpToDate
}
~~~

**Lưu ý:** policy object không nhận `platform`/`channel` vì ví dụ đã giả định chúng được validate **trước** khi gọi. Hệ thống production cần model riêng cho `INVALID_POLICY`, `UNKNOWN_OFFLINE`, TTL, capability-gating per API và OS compatibility. `StoreAvailability.AVAILABLE` được xác minh từ provider/channels, không bằng cách so số build trên một trang web bất kỳ.

### 9.1. JUnit cho ngưỡng và không có bản trên store

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class UpgradeDecisionTest {
    private val p = MobileVersionPolicy(
        minSupported = 421,
        recommended = 423,
        latestForCohort = 424
    )

    @Test fun oldBuildRequiresUpdate() {
        assertEquals(
            UpgradeDecision.RequireAvailable,
            decideUpgrade(420, p, StoreAvailability.AVAILABLE)
        )
    }

    @Test fun oldBuildWithNoUpdateHasRecoveryState() {
        assertEquals(
            UpgradeDecision.RequireUnavailable,
            decideUpgrade(420, p, StoreAvailability.UNAVAILABLE)
        )
    }

    @Test fun supportedButOldBuildIsDismissible() {
        assertEquals(
            UpgradeDecision.Recommend,
            decideUpgrade(421, p, StoreAvailability.AVAILABLE)
        )
    }

    @Test fun latestBuildDoesNotPrompt() {
        assertEquals(
            UpgradeDecision.UpToDate,
            decideUpgrade(424, p, StoreAvailability.UNKNOWN)
        )
    }

    @Test fun missingPolicyIsNotInvented() {
        assertEquals(
            UpgradeDecision.UnknownPolicy,
            decideUpgrade(420, null, StoreAvailability.UNKNOWN)
        )
    }
}
~~~

Các tests chỉ chứng minh **pure decision logic**, không chứng minh người dùng có thật sự cài được build424, không chứng minh quyền B→73 bị chặn và không đo dữ liệu ngoại tuyến qua quá trình cập nhật.

## 10. Policy và UI lifecycle: đừng kiểm một lần rồi giữ mãi

Điểm kiểm hợp lý:

1. Khởi động app: render minimal loading/offline state; **không che dữ liệu staged bằng splash vĩnh viễn**.
2. Khi app vào foreground sau khoảng thời gian đủ dài: refresh policy async, áp TTL/backoff.
3. Trước thao tác có rủi ro cao (upload/chỉnh đơn): server response là **nguồn cuối** về tương thích; nếu `CLIENT_UPGRADE_REQUIRED` chuyển sang UX bảo vệ.
4. Sau return từ store: kiểm **installed build thật**, không tin user đã nhấn “Update”.
5. Sau Play flexible download: xử lý install completion và app restart theo API; khi khởi động lại kiểm build mới.
6. Sau account switch: hủy những UI prompt/request mang session A và xây UI mới theo B mà **không trộn nội dung tenant**.
7. Khi offline: không busy-loop kiểm store mỗi giây; cho hoạt động local theo quyền/khả năng.

### 10.1. Một trạng thái UX không nên bám vĩnh viễn vào Activity/Scene

Khi Activity Android bị recreate do rotation/process death hoặc iOS scene lifecycle thay đổi, cần:
- Khôi phục decision từ policy + installed build **vừa được xác minh**, không serialize “đã cập nhật xong” thành bool giả.
- Không gọi Play immediate update liên tục trong `onResume` sau khi người dùng đã hủy; dùng throttling/backoff và kiểm `DEVELOPER_TRIGGERED_UPDATE_IN_PROGRESS` khi phù hợp.
- Với flexible update, không quên download state `DOWNLOADED` và phải hoàn thành cài đặt khi sẵn sàng.
- Với iOS, mở App Store **không** cung cấp callback đáng tin rằng binary đã được cài; re-evaluate trên app relaunch/foreground, không tự đóng gate sau khi user quay về.

## 11. Backend nên trả lỗi “client quá cũ” riêng với authentication/authorization

Mẫu response cho một thao tác **bị chặn theo protocol**:

~~~http
HTTP/1.1 426 Upgrade Required
Content-Type: application/json

{
  "code": "CLIENT_UPGRADE_REQUIRED",
  "platform": "android",
  "minimumSupportedBuild": 421,
  "currentBuild": 420,
  "requiredFor": "proof.upload",
  "requestId": "opaque-request-id-123",
  "messageKey": "delivery.update.required"
}
~~~

Đây là **hợp đồng API minh họa**, không là chuẩn Android/iOS bắt buộc. Một backend có thể dùng HTTP status khác theo kiến trúc, nhưng nên giữ `code` máy đọc được ổn định và không bắt UI suy đoán từ nội dung text. Nếu token B không có quyền order73, server phải trả lỗi **authorization** thích hợp **dù client là phiên bản mới nhất**. Không che mọi `403`/`401` thành “Hãy cập nhật”.

### 11.1. Nhất quán giữa client và server

| Phản hồi | Client phải hiểu | Việc server vẫn kiểm |
| --- | --- | --- |
| `CLIENT_UPGRADE_REQUIRED` | Chặn thao tác không tương thích, hiển thị update/recovery | Min protocol, auth/tenant |
| `UNAUTHORIZED` | Đăng nhập lại nếu cần, không khoác áo version gate | Token expiry/authentication |
| `FORBIDDEN_RESOURCE` | Không cho xem đơn A từ session B | Ownership/tenant |
| `CONFLICT_ALREADY_COMMITTED` | Reconcile idempotent receipt, không gửi duplicate | Unique `op-73` |
| `OFFLINE/NETWORK_TIMEOUT` | Giữ outbox local chờ retry, status unknown | Không suy server đã/ chưa commit |
| `MAINTENANCE` | Maintenance UX, không khẳng định cần binary mới | Feature availability |
| `STORE_UPDATE_UNAVAILABLE` (client state) | Không lặp “Update now” vô dụng | Không có quyền tự sửa server gates |

**Đừng** dùng một vòng lặp “nhận 426 → mở store → không thấy update → return → nhận 426” mà không có **support/retry path** và telemetry.

## 12. Remote config: TTL, policy revision, kiểm tính toàn vẹn và đường lui

Remote config giúp thay minSupported khi backend đã chuẩn bị, nhưng nó cũng là **điểm rủi ro lớn**: một sai số duy nhất có thể khóa hàng trăm nghìn thiết bị.

Quy trình tối thiểu:
- Tạo `policyRevision` và immutable audit log **ai thay đổi gì, khi nào, lý do/issue**.
- Kiểm điều kiện `minimum ≤ recommended ≤ latestAvailableForCohort` và xác minh store eligibility trước khi publish hard gate.
- Áp dụng rollout canary/cohort, preview effect counts, cảnh báo unusual spike `RequireUnavailable`.
- Sử dụng TLS và xác thực endpoint; nếu policy cần tin cậy offline chống giả mạo/tamper, có thể ký payload hoặc pin public key theo threat model, nhưng **không** coi client signature verify là thay server-side enforcement.
- TTL không nên khiến cùng user bị nhắc mỗi 3 giây; có rate-limit/backoff, ETag và last-known-good khi phù hợp.
- Có **kill switch/rollback có phân quyền** cho policy sai, nhưng không mở lại API thật sự unsafe chỉ để hết cảnh báo.
- Trước khi client cũ không hiểu JSON fields mới, backend giữ schema backward-compatible hoặc trả subset phiên bản 1.
- Không đặt một mốc `effectiveAt` dựa duy nhất giờ máy do user đổi; server quyết định thời điểm yêu cầu compatibility.

**Điều không nên làm:** ghi minSupported=424 để tăng adoption khi build424 chưa được phê duyệt/lan truyền tại App Store/Play. Việc “rollback config” sửa được một số rollout mistake, nhưng nếu backend đã bỏ giao thức cũ thì còn cần **server compatibility patch** hoặc **kênh hỗ trợ an toàn**.

## 13. Android: Google Play In-App Updates hỗ trợ hai luồng UX

Google Play Core In-App Updates cung cấp hai luồng chính ([Android Developers](https://developer.android.com/guide/playcore/in-app-updates)):

| Luồng | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| **Flexible** | Play tải update trong nền, app có thể tiếp tục hoạt động; ứng dụng theo dõi download và yêu cầu hoàn tất cài đặt | Nâng cấp thông thường; chức năng hiện tại còn an toàn |
| **Immediate** | Luồng toàn màn hình do Play quản lý, dành cho cập nhật quan trọng; người dùng thường phải hoàn tất để tiếp tục dùng UI liên quan | Giao thức/bảo mật cũ không thể tiếp tục |
| **Mở trang Play Store** | Intent/link dẫn tới listing, người dùng tự thao tác | Không dùng Play Core được, cần hỗ trợ hoặc đường thay thế phù hợp |
| **Ngoài Play/managed distribution** | Phải theo updater của MDM, enterprise hoặc kênh chính thức | App cài bằng nguồn khác; không giả Play Core tự xử lý |

Play Core chỉ khả dụng theo điều kiện hỗ trợ (tài khoản Play sở hữu app, applicationId/signature, bản mới có versionCode cao hơn, thiết bị/kênh tương thích, chính sách provider). **Immediate không phải quyền “tự ép OS cài bản mới”.** Người dùng vẫn có thể hủy hoặc update thất bại và Play availability có thể là unknown/unavailable; **server gating** mới quyết định những request nào không được nhận.

### 13.1. Android In-App Updates không thay version policy của sản phẩm

Nếu minSupported=421 và installed=420, policy cho biết upload không an toàn. Nhưng Play API có thể trả:
- `UPDATE_AVAILABLE` và `IMMEDIATE` allowed → có thể trình immediate flow;
- `UPDATE_AVAILABLE` nhưng chỉ `FLEXIBLE` allowed → dùng flow được phép hoặc chuyển sang trang store/support;
- không có update → màn `REQUIRE_UNAVAILABLE` với Help/Retry;
- `DEVELOPER_TRIGGERED_UPDATE_IN_PROGRESS` → resume flow theo lifecycle, không khởi động lại vô hạn;
- user hủy → ở lại màn giải thích yêu cầu phiên bản mới, **không giả đã update**.

Không gọi `startUpdateFlowForResult` chỉ vì minSupported lớn hơn số local; phải lấy `AppUpdateInfo` từ Play và xác nhận `isUpdateTypeAllowed(...)`. Một object `AppUpdateInfo` chỉ dùng để start flow **một lần**; khi cần retry, lấy thông tin mới theo [Google Play Core Kotlin/Java guide](https://developer.android.com/guide/playcore/in-app-updates/kotlin-java).

## 14. Kotlin: ví dụ Play Core immediate với Activity Result API

Ví dụ dưới đây chỉ minh họa **đường đi hợp lệ** khi policy đã quyết định hard gate. Nó yêu cầu thư viện `com.google.android.play:app-update` (và bản `app-update-ktx` tương thích nếu dùng extensions), Activity Result APIs và app được phân phối bởi Play theo điều kiện. Dependencies/version phải được pin theo tài liệu/AGP thực tế.

~~~kotlin
import android.app.Activity
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import com.google.android.play.core.appupdate.AppUpdateManagerFactory
import com.google.android.play.core.appupdate.AppUpdateOptions
import com.google.android.play.core.install.model.AppUpdateType
import com.google.android.play.core.install.model.UpdateAvailability

class UpdateRequiredActivity : ComponentActivity() {
    private val manager by lazy {
        AppUpdateManagerFactory.create(this)
    }
    private val launcher = registerForActivityResult(
        ActivityResultContracts.StartIntentSenderForResult()
    ) { result ->
        // RESULT_OK của hệ thống không phải bằng chứng app đã
        // cài xong binary mới. Kiểm installed build sau relaunch.
        if (result.resultCode != Activity.RESULT_OK) {
            showUpdateRecovery()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // UI cần lý do, retry và support; không gọi start
        // trong một loop không có tương tác/backoff.
        showUpdateRequiredScreen()
    }

    fun onUserChoosesUpdate() {
        manager.appUpdateInfo.addOnSuccessListener { info ->
            val available =
                info.updateAvailability() ==
                    UpdateAvailability.UPDATE_AVAILABLE
            val immediateAllowed =
                info.isUpdateTypeAllowed(
                    AppUpdateType.IMMEDIATE
                )
            if (available && immediateAllowed) {
                manager.startUpdateFlowForResult(
                    info,
                    launcher,
                    AppUpdateOptions.newBuilder(
                        AppUpdateType.IMMEDIATE
                    ).build()
                )
            } else {
                showUpdateRecovery()
            }
        }.addOnFailureListener {
            showUpdateRecovery()
        }
    }

    override fun onResume() {
        super.onResume()
        manager.appUpdateInfo.addOnSuccessListener { info ->
            if (info.updateAvailability() ==
                UpdateAvailability
                    .DEVELOPER_TRIGGERED_UPDATE_IN_PROGRESS
            ) {
                manager.startUpdateFlowForResult(
                    info,
                    launcher,
                    AppUpdateOptions.newBuilder(
                        AppUpdateType.IMMEDIATE
                    ).build()
                )
            }
        }
    }

    private fun showUpdateRequiredScreen() {
        // TODO: Compose/View update screen, accessibility,
        // explanation, owner-safe local data, Help/Retry buttons.
    }

    private fun showUpdateRecovery() {
        // TODO: "Chưa thể cập nhật", store/support fallback,
        // do NOT unlock unsafe upload operations.
    }
}
~~~

Đây là **skeleton có TODO**, chưa có DI, view state, policy fetch, installed-version recheck, UX backoff hay error analytics. **Không dùng như app production nguyên xi**. `onResume` cần quản lý state/launcher/busy flag để tránh hai flow cùng mở; actual production nên kiểm condition theo phiên bản Play Core SDK và xử lý result state. Play sẽ tự xử lý cài đặt/restart của immediate flow khi thành công, nhưng app vẫn phải xác minh binary mới **sau** quá trình đó.

### 14.1. Điều kiện trước khi khởi chạy immediate

- Đảm bảo user không đang điền form, chụp ảnh hoặc edit nội dung chưa staged/committed local.
- Lưu atomically pending proof/outbox trước khi chuyển Activity; không giữ file chỉ trong RAM.
- Không cho A data lộ trong UI B khi flow update chạy qua logout/account change.
- Nếu server không còn hỗ trợ v420, chặn upload online nhưng vẫn cho xem trạng thái pending được phép.
- Khi user hủy hoặc install fail, **không tự xóa proof**, không vô hạn lặp prompt.
- Không kích immediate flow khi app vừa foreground hàng chục lần chỉ vì `onResume`, trừ nhánh resume đúng quy định.

## 15. Android flexible update: download, completion và recovery

Với bản 421/422 vẫn được hỗ trợ online nhưng chưa phải build423+, **flexible** thường phù hợp vì người dùng không phải bỏ dở việc giao hàng. API flow cơ bản:

1. Check `AppUpdateInfo` và `UPDATE_AVAILABLE`, `isUpdateTypeAllowed(FLEXIBLE)`.
2. Chỉ bắt đầu flexible khi user đồng ý hoặc policy nhắc đúng thời điểm.
3. Đăng ký `InstallStateUpdatedListener` khi cần progress; quản lý register/unregister theo lifecycle.
4. Khi install status `DOWNLOADED`, chỉ gọi `completeUpdate()` khi việc dang dở đã an toàn; có thể hiển thị snackbar “Khởi động lại để hoàn tất”.
5. Sau update/restart, kiểm installedBuild và policy mới. Nếu download thất bại/cancel, trả về state phù hợp.
6. Không coi tải 100% là ứng dụng đã cập nhật: **download và install là các bước khác nhau**.

### 15.1. Đoạn mã theo dõi trạng thái (minh họa)

~~~kotlin
import com.google.android.play.core.install.InstallStateUpdatedListener
import com.google.android.play.core.install.model.InstallStatus

// "manager" là AppUpdateManager đã được khởi tạo
// trong lifecycle owner. Đây là fragment, không độc lập.
val listener = InstallStateUpdatedListener { state ->
    when (state.installStatus()) {
        InstallStatus.DOWNLOADED -> {
            // Hiển thị "Đã tải xong, khởi động lại khi sẵn sàng".
            showReadyToInstall()
        }
        InstallStatus.FAILED -> showUpdateRecovery()
        InstallStatus.CANCELED -> showUpdateRecovery()
        else -> Unit
    }
}
manager.registerListener(listener)

// Trong callback nút "Hoàn tất", sau khi local state
// đã được lưu và người dùng chấp thuận:
fun finishUpdateWhenSafe() {
    manager.completeUpdate()
}

// Khi lifecycle owner không còn theo dõi:
manager.unregisterListener(listener)
~~~

Phân mảnh trên là **mã diễn giải**, đòi `manager` và các functions UI/registration được định nghĩa trong lớp thực; không copy top-level `val` cùng `fun` rồi coi là app build được. Play API có thêm error states và background-install semantics; xem tài liệu version dùng. Không gọi `completeUpdate()` trước khi đủ điều kiện và không giả nó tự xóa local data.

### 15.2. Trường hợp update bị cắt ngang

- Process bị kill khi download: kiểm Play manager state ở lần foreground tiếp theo.
- Người dùng tắt máy/thiếu dung lượng: giữ local outbox, hiển thị thông tin rõ.
- Không có Google Play Services hoặc sideload: **không** fallback bằng silent APK installer không có quyền; dùng nguồn phân phối đã phê duyệt.
- Thiết bị khóa qua MDM/work profile: hướng user/administrator tới kênh được quản lý.
- Một tài khoản Play khác không sở hữu app: Play availability có thể khác, không quy kết server compatibility “đã sửa”.

## 16. Kiểm thử Android In-App Updates qua đúng phân phối

Theo [Android: Test in-app updates](https://developer.android.com/guide/playcore/in-app-updates/test), internal app sharing giúp thử update với app cài từ internal sharing link và **bản mới có versionCode cao hơn**. Những lưu ý:

- Thiết bị/app phải đáp ứng điều kiện Play, applicationId và signing key phù hợp.
- Tài khoản test cần sở hữu app; cài qua đường distribution tương ứng.
- Bản update phải có versionCode **cao hơn** installed build.
- Test chọn immediate/flexible, user cancel, no available update, thiếu network/storage, process death và quay về app.
- `inAppUpdatePriority` không được hỗ trợ theo cùng cách trong internal app sharing; không dùng đó để chứng minh production priority flow.
- Không lấy kết quả sideload debug APK thành bằng chứng Play Core hoạt động với production signing và cohort.
- Báo cáo test có source/build ID, account test, installer, device/OS, store version, expected/actual và permission state.

### 16.1. Ma trận test theo flow

| Trường hợp | Expected |
| --- | --- |
| Installed420, Play thấy 424, immediate allowed | Hiển thị flow chính thức; không mở unsafe upload khi chưa nâng |
| Installed420, update not available do region/track | Recovery Help/Retry; không vòng lặp |
| Installed421, Play thấy 424, flexible allowed | Download trong lúc app an toàn còn chạy |
| Flexible status DOWNLOADED, user đang nhập form | Đợi save/commit, nhắc hoàn tất sau |
| Immediate user cancel | Vẫn hard-gated nếu server cần, cho trợ giúp |
| Immediate in progress sau Activity recreation | Resume đúng state, không mở 2 flow |
| Installer không phải Play | Play Core không được giả khả dụng; dùng provider phù hợp |
| Installed424 sau update | Re-evaluate version/policy và server compatibility |
| Old Android OS không cài build424 | Unsupported OS recovery path, không giả cập nhật thành công |
| Server minSupported cao hơn store bản cho user | Báo config inconsistency/incident, không bảo “nhấn lại mãi” |

## 17. iOS: mở App Store an toàn, không giả có “forced install” SDK

Trên iOS, ứng dụng có thể đưa người dùng tới **trang App Store của chính ứng dụng** hoặc trình bày sản phẩm App Store bằng StoreKit khi phù hợp. **Không có đối ứng tổng quát của Google Play Core immediate/flexible** để một ứng dụng iOS của bên thứ ba bí mật tải và cài lại IPA từ trong app như một update API. Người dùng, App Store/MDM và OS kiểm soát việc tải/cài đặt theo kênh phân phối.

Vì vậy “bắt buộc cập nhật” trên iOS thường là:
- backend chặn **chức năng online thật sự không còn tương thích**;
- app hiển thị màn giải thích, nút “Mở App Store” và lối Help/Retry;
- khi app foreground trở lại, **kiểm `CFBundleVersion` đang chạy**, không coi việc mở link là đã cài;
- nếu App Store chưa có bản cho iOS/region/Apple ID, đưa ra hỗ trợ thay vì vòng lặp.

### 17.1. SwiftUI dùng `openURL` tới trang app

~~~swift
import SwiftUI

struct RequiredUpgradeView: View {
    @Environment(\.openURL) private var openURL

    // ID dưới đây chỉ là PLACEHOLDER không phải app thật.
    private let listingURL = URL(
        string: "https://apps.apple.com/app/id1234567890"
    )!

    var body: some View {
        VStack(spacing: 18) {
            Text("Cần cập nhật Delivery")
                .font(.title2).bold()

            Text(
                "Phiên bản này không còn tương thích " +
                "với chức năng đồng bộ. " +
                "Chứng từ đã lưu sẽ được giữ " +
                "trong quy trình cập nhật bình thường."
            )

            Button("Mở App Store") {
                openURL(listingURL) { accepted in
                    // accepted là đã nhận mở URL, KHÔNG
                    // phải xác nhận binary mới đã cài.
                    if !accepted {
                        // TODO: trình bày đường Help/Retry.
                    }
                }
            }

            Button("Thử lại") {
                // TODO: kiểm installed build + policy,
                // không tự bỏ hard gate nếu vẫn old.
            }
        }
        .padding()
    }
}
~~~

Đây là **UI mẫu với URL không có app thật**, chưa localization, accessibility label đầy đủ, support fallback, image state, session/actor logic. Link production cần được **allowlist** theo app ID và domain App Store chính thức; tránh tin một URL tùy ý từ remote config rồi mở phishing site. [Apple: SwiftUI OpenURLAction](https://developer.apple.com/documentation/swiftui/openurlaction) xác nhận `openURL` chỉ xử lý mở URL, không kiểm cài update.

### 17.2. `SKStoreProductViewController` không phải API cưỡng chế update

StoreKit `SKStoreProductViewController` có thể trình bày trang sản phẩm App Store trong một UI phù hợp, nhưng theo [Apple documentation](https://developer.apple.com/documentation/storekit/skstoreproductviewcontroller), nó là controller trình bày product page, **không xác nhận người dùng cài bản mới và không cấp quyền override App Store**. Với màn hard gate, link chính thức và nút hỗ trợ thường ít phức tạp hơn một modal mua sản phẩm. Không dùng API StoreKit dành cho in-app purchases để “kiểm version của app” nếu không có hợp đồng tương ứng.

## 18. iOS phased release, storefront và khả năng người dùng chưa thấy bản mới

Apple App Store Connect hỗ trợ **phased release for automatic updates**; một phiên bản update có thể được mở dần cho nhóm người dùng bật tự động cập nhật trong khoảng thời gian do Apple quản lý. Theo [App Store Connect version information](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information), đây là cấu hình phân phối khác việc bản binary được reviewer phê duyệt.

**Hệ quả cho version gate:**
- Không bật hard gate theo giả định “đã submit” hoặc “đã approved” là đủ.
- Khi dùng phased release, kiểm trường hợp user chưa tự nhận update; một số người có thể tự truy cập update thủ công tùy trạng thái storefront nhưng phải **xác minh đường thật**.
- Region/OS/device/Apple ID có thể thấy phiên bản khác nhau; đừng coi một query store lookup ở một khu vực là nguồn tuyệt đối.
- AppStore có thể propagates metadata theo thời gian; backend nên chờ availability verification hoặc có cách giảm policy nhanh.
- Với TestFlight, App Store public link không nhất thiết cập nhật đúng beta build; phân biệt channel.
- Nếu bản sửa đã tăng **minimum iOS** lên iOS18 mà người dùng còn iOS17, hard gate cần policy xử lý thiết bị không thể update, không nói “Cập nhật sẽ giải quyết mọi thứ”.

### 18.1. Mức độ “bắt buộc” hợp lý

Nếu lỗi bảo mật tồn tại trong client420 làm leak tenant A/B khi gọi API v1, server không nên chấp nhận request nguy hiểm từ v1. Nhưng nếu chỉ thay màu nút hoặc thêm dark mode, một full-screen chặn toàn bộ màn hình có thể gây hại UX và khó giải thích với App Review. Hãy cung cấp chức năng cốt lõi đúng như app mô tả, hạn chế spam prompt và tôn trọng [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/). **Không suy ra một quy tắc Apple tuyệt đối rằng mọi mandatory-update screen đều bị cấm hoặc mọi màn như vậy đều được duyệt.**

## 19. Nâng cấp khi còn dữ liệu ngoại tuyến chưa đồng bộ

Với Delivery, tài khoản A có thể đã chọn proof18MiB lúc mất mạng, nhưng server chưa cấp ACK. Nếu ngay lúc đó app hiện màn “Cập nhật bắt buộc”, người dùng rất dễ **gỡ ứng dụng và cài lại** khi nút cập nhật không hoạt động. Gỡ app/xóa dữ liệu có thể xóa storage sandbox và metadata của outbox. Vì thế một version gate không thể được đánh giá chỉ bằng “nút Update có mở store”.

### 19.1. Các state phải bảo toàn

| State | Ví dụ | Yêu cầu trước/sau update |
| --- | --- | --- |
| Proof file staged | `proof-73` 18.874.368 byte ở private storage | File tồn tại, hash/size đúng, owner A |
| Outbox metadata | `op-73`, order73, tenant `org-1` | Không sinh operation ID mới chỉ vì nâng cấp |
| Upload progress | 7/20 chunk đã ACK theo protocol (fixture riêng) | Không suy “7 chunk” có nghĩa server đã commit |
| Server receipt | `BB-73` hoặc trạng thái unknown sau ACK loss | Reconcile idempotently, không tạo receipt trùng |
| Auth session | A đã logout/B login | Không dùng token B để upload proof A |
| Local DB schema | v3 trước update, v4 sau update | Migration atomic, backward compatibility theo plan |
| URI grant/file access | Camera/Photo Picker content URI đã chọn | Stage file bền khi còn quyền; không giả URI sống mãi |
| Security state | file encryption key and session ownership | B không được thấy dữ liệu giải mã của A |

Một hard gate có thể chặn **thao tác mạng không tương thích** nhưng không được tự động xóa file/outbox. “Read-only safe” nghĩa là chỉ hiển thị **metadata/ảnh đã được chủ sở hữu hiện tại phép xem**; nếu account A đã logout và B login, UI B vẫn không được duyệt local files của A.

### 19.2. Chuỗi chuyển trạng thái cập nhật an toàn

~~~text
S0: A active, staged op-73 / proof-73, pending upload
S1: server returns CLIENT_UPGRADE_REQUIRED for proof.upload
S2: app saves state atomically and marks op-73 BLOCKED_VERSION
S3: UI shows Update Required + "pending data preserved"
S4: user upgrades via Play/App Store; app process restarts
S5: new binary migrates local schema transactionally
S6: user reauthenticates A if needed; policy/protocol rechecked
S7: app reconciles op-73 with backend by immutable idempotency key
S8: upload only if still pending and A authorized; one BB-73

Branch U (independent):
S3 → store UNAVAILABLE → support/retry, no deletion

Branch B (independent):
S4 → B login → no A data visible; A op-73 remains owned by A
~~~

Các nhánh U/B **không nối** với đường happy path nếu không có dữ liệu tương ứng. `BLOCKED_VERSION` là app state được đề xuất, không là WorkManager/iOS native enum. Khi server cho phép resume protocol mới, phải ánh xạ metadata cũ có kiểm schema; nếu cannot migrate, chuyển **RECOVERY_REQUIRED** và có hướng hỗ trợ có kiểm quyền.

### 19.3. Không để “nút Cập nhật” ghi đè atomic save

- Stage file bằng temp → fsync/atomic rename hoặc cơ chế transactional phù hợp, rồi commit metadata.
- Không chỉ giữ `content://`/Photo Picker URL trỏ tới nguồn có thể bị revoke.
- Trước khi update dùng event-driven save, không block main 18 MiB trong UI thread.
- Không gọi `clearStorage()` hoặc `logout()` như một tác dụng phụ của update prompt.
- Nếu update có thể gián đoạn `WorkManager`/`URLSession`, nên có durable receipt reconciliation và bounded retries, không hứa task luôn chạy xuyên lúc install.
- Nếu user gỡ ứng dụng thay vì update bình thường, **không cam kết dữ liệu private sandbox được giữ**; UX cảnh báo rõ ràng khi có pending unsynced work.
- Không tự xuất proof thô ra public Downloads/iCloud để “cứu dữ liệu” nếu chưa có user authorization và encryption policy.

## 20. Migration và tương thích ngược: nâng client chưa hẳn an toàn nếu DB/SDK đổi

App version421 có thể cần database schema v4 trong khi build420 dùng v3. Sau khi cập nhật:
1. Migrate database theo **schema version**, không theo versionName hiển thị.
2. Migrate outbox keys/owner/session epochs và bảo vệ file references.
3. Không nhân operation IDs hoặc tạo thêm receipt chỉ vì record mới.
4. Test cả **cold launch** và **process death giữa migration**.
5. Lưu data backup/recovery có phân quyền khi migration fail, không tự destructive fallback với proof chưa upload.
6. Ưu tiên schema/API theo **expand → migrate → contract**; server đón cả old và new client trong khoảng grace period.
7. Nếu schema mới không hỗ trợ rollback về binary cũ, **đừng hứa “cài lại version420”** mà dữ liệu vẫn đọc được.
8. Với encrypted storage/Keychain/Android Keystore, test key continuity và device-lock state; không giả backup/restore được mọi khóa.

### 20.1. Ma trận migration cần nằm trong release test

| Đầu vào | Bản được cài | Expected |
| --- | --- | --- |
| Local v3 sạch | Client421 schema v4 | Migration thành công, dữ liệu không đổi |
| Local v3 còn `op-73` pending | Client421 | Proof18MiB + owner A + operation ID giữ |
| Local v3 server đã commit nhưng ACK mất | Client421 | Reconcile `op-73`, không tạo 2 `BB-73` |
| v3 bị corrupt/đầy đĩa | Client421 | Recover/notify, không destructive silent wipe |
| A logout/B login giữa migrate | Client421 | B không xem A; migrate vẫn scoped |
| Process kill lúc migrate | Client421 restart | Transaction recovery đúng, không double-import |
| Upgrade qua nhiều releases 418→424 | Client424 | Migration chain hoặc migration từ version cũ được test |
| Downgrade v4→v3 (nếu OS/MDM cho phép) | Client420 | Không khẳng định được hỗ trợ; policy bảo vệ dữ liệu |

**Không lấy việc app splash không crash làm chứng cứ migration thành công**. Check file hashes, row ownership, operation receipts và actual database schema.

## 21. Khi thiết bị hoặc kênh phân phối không thể nhận bản mới

Một nhóm đáng chú ý là **genuine update-unavailable**: cùng lúc server ngừng giao thức cũ, nhưng store không cho người dùng thiết bị đó cài binary mới.

### 21.1. Phân loại nguyên nhân và lối thoát

| Lý do | Dấu hiệu | UX/recovery |
| --- | --- | --- |
| Minimum OS mới cao hơn OS hiện tại | Store báo không tương thích | Hướng nâng OS/thiết bị, support, giữ local data |
| Phased rollout/cohort chưa đến lượt | Store chưa hiện update | Kiểm store status, chờ propagation, rollback min policy nếu an toàn |
| Sai tài khoản Play/App Store | Update availability khác account sở hữu | Hướng dẫn đăng nhập đúng account/kênh, không yêu cầu credential trong app |
| MDM/work profile quản lý cài đặt | Người dùng không có quyền tự cài | Liên hệ admin/kênh MDM, không sideload bừa |
| Thiếu storage/điện/network | Download/cài lỗi | Giải thích bước khắc phục, không hủy staged files |
| App sideload/enterprise, không Play | Play Core unavailable | Kênh chính thức tương ứng, verify package/signer |
| App Store region/country unavailable | Listing không hiển thị cho storefront | Hỗ trợ vùng phân phối, không gửi link giả |
| App bị delisted/removed | Không có bản để cập nhật | Escalate release engineering, kế hoạch hỗ trợ dữ liệu |
| Bundle ID/applicationId đổi | Store coi là app khác | Không giả update in-place; migration plan riêng, ownership và backup |
| Binary mới không hỗ trợ CPU/ABI cũ | Store lọc thiết bị | Chính sách end-of-support rõ và data recovery |

“Không hỗ trợ hệ điều hành cũ” là **quyết định sản phẩm có tác động dữ liệu và accessibility**, không chỉ thay `minSdk`/deployment target. Nếu người dùng không có thiết bị thay thế, cần nêu rõ giới hạn dịch vụ và kênh xử lý dữ liệu của họ, theo policy tổ chức.

### 21.2. Quy tắc cứu hộ khi old OS bị chặn

- Giữ các thao tác local **an toàn và đúng quyền** nếu threat model cho phép.
- Với server API không an toàn, không mở lại quyền chỉ để tạo đường upload; có thể thiết kế **cầu nối dữ liệu** với re-authentication, format validation và idempotency phía server.
- Nếu hỗ trợ export pending data, xuất qua workflow có xác thực/ủy quyền rõ, mã hóa và audit; không tự đẩy chứng từ A sang thư mục công khai.
- Không đề xuất gỡ và cài lại khi chưa có backup/restore xác minh; gỡ có thể mất proof unsynced.
- Hỗ trợ user nhận diện build/OS/channel qua màn trợ giúp không lộ token hoặc PII.
- Không yêu cầu đổi iCloud/Google account hoặc hạ cài đặt bảo mật mà không có lý do/phê duyệt.

## 22. Swift: policy và kiểm build iOS khi foreground trở lại

Trên iOS, đọc `CFBundleVersion` qua `Bundle.main.object(forInfoDictionaryKey:)` rồi parse **theo quy ước build hiện hành của sản phẩm**. Với fixture build numbers là **chuỗi số nguyên thập phân không dấu chấm**:

~~~swift
import Foundation

enum VersionStatus: Equatable {
    case unknown
    case upToDate
    case optional
    case recommend
    case requireAvailable
    case requireUnavailable
}

struct IosVersionPolicy: Equatable {
    let minSupported: Int
    let recommended: Int
    let latestForCohort: Int

    var isValid: Bool {
        minSupported >= 0 &&
        minSupported <= recommended &&
        recommended <= latestForCohort
    }
}

func parseNumericBuild(_ text: String) -> Int? {
    guard !text.isEmpty,
          text.utf8.allSatisfy({ $0 >= 48 && $0 <= 57 })
    else { return nil }
    return Int(text)
}

func decideIosVersion(
    installed: Int?,
    policy: IosVersionPolicy?,
    canUpdate: Bool?
) -> VersionStatus {
    guard let installed, let policy, policy.isValid,
          installed >= 0 else {
        return .unknown
    }
    if installed < policy.minSupported {
        return canUpdate == true
            ? .requireAvailable
            : .requireUnavailable
    }
    if installed < policy.recommended { return .recommend }
    if installed < policy.latestForCohort { return .optional }
    return .upToDate
}

// Chỉ khi bundle dùng CFBundleVersion là số nguyên như fixture:
func installedBuildNumber() -> Int? {
    guard let value = Bundle.main.object(
        forInfoDictionaryKey: "CFBundleVersion"
    ) as? String else { return nil }
    return parseNumericBuild(value)
}
~~~

Apple `CFBundleVersion` có thể chứa **một đến ba thành phần số ngăn bằng dấu chấm**; khi dự án dùng `"1.2.10"`, hàm `parseNumericBuild` trên cố ý trả nil, **không tự biến thành version 0**. Production cần **comparator tuple validated** theo chính sách build, hoặc map sang server-recognized monotonically increasing release sequence. Không thay `CFBundleVersion` bằng `CFBundleShortVersionString` rồi so lexical.

### 22.1. XCTest tách các trạng thái bắt buộc

~~~swift
import XCTest

final class IosVersionPolicyTests: XCTestCase {
    private let policy = IosVersionPolicy(
        minSupported: 421,
        recommended: 423,
        latestForCohort: 424
    )

    func testRequireWhenStoreHasNewBuild() {
        XCTAssertEqual(
            decideIosVersion(
                installed: 420,
                policy: policy,
                canUpdate: true
            ),
            .requireAvailable
        )
    }

    func testRequireButUnreachableStoreIsNotAllow() {
        XCTAssertEqual(
            decideIosVersion(
                installed: 420,
                policy: policy,
                canUpdate: false
            ),
            .requireUnavailable
        )
    }

    func testSupportedOldBuildIsRecommendation() {
        XCTAssertEqual(
            decideIosVersion(
                installed: 422,
                policy: policy,
                canUpdate: true
            ),
            .recommend
        )
    }

    func testDotSeparatedBuildIsNotSilentlyParsedWrong() {
        XCTAssertNil(parseNumericBuild("1.2.10"))
        XCTAssertNil(parseNumericBuild("420a"))
        XCTAssertEqual(parseNumericBuild("420"), 420)
    }

    func testMalformedPolicyIsUnknownNotUnlocked() {
        let invalid = IosVersionPolicy(
            minSupported: 425,
            recommended: 423,
            latestForCohort: 424
        )
        XCTAssertEqual(
            decideIosVersion(
                installed: 420,
                policy: invalid,
                canUpdate: true
            ),
            .unknown
        )
    }
}
~~~

Đây là **unit tests của phép quyết định**, chưa kiểm App Store có bản mới, chưa cài app, chưa test iOS background task hay Keychain. `canUpdate` là nguồn phân phối đã xác minh ngoài module này; nếu unknown, hard gate có lối hỗ trợ, không giả true.

## 23. Kế hoạch rollout đúng thứ tự: không nâng ngưỡng trước khả năng cập nhật

### 23.1. Chuỗi triển khai được khuyến nghị

1. **Inventory:** số active clients theo platform/build/channel/OS/region, pending outbox versions và API/protocol dùng.
2. **Chuẩn bị server:** hỗ trợ old/new protocol song song nếu có thể, hoặc xây endpoint migration có xác thực và an toàn.
3. **Build/test release421+:** signed AAB/IPA, DB migration old→new, A/B isolation, idempotent `op-73`, native symbols/R8/dSYM, device OS matrix.
4. **Publish bản mới:** Google Play tracks và App Store/TestFlight theo cohort đúng; kiểm app có thể cập nhật trên thiết bị đại diện.
5. **Khuyến nghị nâng:** banner flexible/soft prompt, help, hỗ trợ devices đang offline hoặc hạn chế storage.
6. **Quan sát adoption và lỗi:** uptake theo cohorts, install failures, store unavailable, update loop, outbox backlog, auth/permission regressions.
7. **Canary minimum policy:** nâng minSupported cho nhóm đã có binary mới và có đường recovery; có rollback và on-call.
8. **Cắt giao thức cũ theo phạm vi:** chỉ khi vừa tương thích vừa có biện pháp bảo vệ cho nhóm không thể nâng; server deny unsafe operations.
9. **Mở rộng dần:** kiểm manual/update availability trên các OS/regions, tránh nâng đồng loạt.
10. **Sunset:** thông báo trước, tài liệu end-of-support, hỗ trợ người dùng và retention dữ liệu đúng quy định.

**Không đảo bước 4 với 7.** Nếu backend minSupportedBuild=424 trong khi App Store/Play chưa cung cấp 424 cho cohort, màn hình hard gate biến thành incident availability. Một rollout tốt có cả **canary policy** chứ không chỉ canary app binary.

### 23.2. Các trạng thái triển khai và an toàn khi rollback

| Tình huống | Đường ứng phó |
| --- | --- |
| Config minSupported phát sai quá cao | Rollback policy version, audit reason; chỉ nới nếu API cũ còn an toàn |
| App mới crash hoặc làm mất data | Pause store rollout, hotfix; không dùng downgrade destructive |
| Bản mới OS không đủ điều kiện | Cập nhật thông điệp hỗ trợ, thêm compatibility release nếu feasible |
| Store propagation chậm | Giữ grace period, kiểm cohort availability |
| Phát hiện security flaw trong old protocol | Server chặn unsafe operation, cung cấp recovery dù store chưa ready |
| New app schema migration hỏng | Dừng adoption, sửa migration/hotfix, không xoá dữ liệu |
| CDN config stale | Ghi policyRevision/TTL/ETag, force refresh có kiểm soát |
| Attacker giả client version header | Server validate capability/protocol và auth, không tin version self-declaration |

### 23.3. Không hứa “rollback tức thì” cho ứng dụng đã cài

Google Play/App Store có cơ chế quản lý rollout nhưng không thể buộc **mọi thiết bị đã cài** quay về binary cũ ngay. Cần backward-compatible server API, feature flags an toàn, hotfix builds và ability to disable affected operations. Với DB đã migrate, downgrade có thể không được hỗ trợ; nếu rollback chính sách minSupported, phải đảm bảo không cho client cũ phá dữ liệu schema mới.

## 24. Telemetry và trải nghiệm: đo người dùng có thoát được yêu cầu cập nhật không?

Một hệ thống update có thể “an toàn” theo backend nhưng làm người dùng mắc kẹt: nhấn cập nhật 10 lần mà store không có bản, không biết pending proof còn hay mất. Cần telemetry **theo cohort**:

| Chỉ số | Định nghĩa | Dùng để làm gì |
| --- | --- | --- |
| `oldBuildActiveRate` | Tỷ lệ active sessions trên build thấp hơn min, theo platform/channel | Ước lượng phạm vi bị ảnh hưởng |
| `updateAvailableRate` | Phiên có update thực sự khả dụng/phiên kiểm hợp lệ | Tìm rollout/store vấn đề |
| `requireUnavailableRate` | Sessions min-blocked nhưng không có update usable | **Cảnh báo lỗi rollout** |
| `promptViewToStoreOpen` | Số mở link/click trên prompt view | UX intent, **không là installed rate** |
| `storeReturnStillOld` | Trở lại foreground nhưng installed build không đổi | Phát hiện loop/unavailable |
| `migrationFailureRate` | Migration attempts fail theo from/to schema | Chặn rollout hỏng dữ liệu |
| `pendingOutboxAge` | Tuổi các operations `BLOCKED_VERSION` | Nguy cơ mất công việc |
| `duplicateReceiptCount` | Số operation có >1 authoritative receipt | **P0 backend defect** |
| `crossTenantLeakSignals` | B thấy A hoặc server trả tài nguyên trái quyền | **P0 privacy** |
| `supportContactRate` | Help/contact requests từ update screen | Chỉ ra cohort bị kẹt |

Định nghĩa denominator, event deduplication và retention rõ; không gộp hai nền tảng hoặc các OS/regions không có update cùng một tỷ lệ. `StoreOpen` **không** chứng minh `UpdateInstalled`; chỉ installed build read trên relaunch/foreground và system/store evidence mới có giá trị.

### 24.1. Không thu thập chứng từ và token trong version events

Ví dụ event tối giản:

~~~json
{
  "event": "upgrade_required_unavailable",
  "platform": "ios",
  "channel": "app-store",
  "installedBuild": "420",
  "minSupportedBuild": "421",
  "policyRevision": "compat-2026-12-15-01",
  "osMajor": 17,
  "availability": "UNAVAILABLE",
  "pendingOutboxCountBucket": "1-5",
  "sessionCorrelationId": "opaque-rotating-id"
}
~~~

**Không gửi** `proof-73` bytes, raw order/customer IDs, bearer tokens, full file paths hay tài khoản Apple/Google vào telemetry. Event có thể lưu **pending count bucket** thay vì operation IDs. Log client/server phải tôn trọng tenant boundary và access/retention policy.

## 25. Chiến lược kiểm thử: policy unit khác với khả năng cài bản cập nhật thật

Một ứng dụng có thể có bộ unit tests `decideUpgrade` 100% PASS nhưng trên iPhone17 người dùng không thấy bản iOS18+, hoặc Play Core không có update vì app không được cài bằng Play. Vì vậy phải phân tầng test theo **quyết định chính sách, khả năng phân phối, vòng đời thiết bị, migration và backend**.

### 25.1. Test pyramid theo rủi ro

| Tầng | Oracle chính | Không chứng minh |
| --- | --- | --- |
| Kotlin/JUnit, Swift/XCTest pure policy | Đúng ngưỡng 420/421/423/424, invalid schema, no-store state | Store thực tế có bản |
| Compatibility contract backend | `CLIENT_UPGRADE_REQUIRED` chỉ cho protocol unsafe, auth B→73 vẫn 403 | App UI có Help/Retry |
| DB/file migration | File18MiB, owner A, outbox `op-73`, schema, checksum | Cài bản thực từ Play/App Store |
| Android Play internal testing | Immediate/flexible, canceled, DOWNLOADED, resume, store eligibility | iOS App Store behavior |
| iOS TestFlight/App Store beta | Link update, return foreground, installed build, profile/OS | Android Play Core |
| Device/OS matrix | Old OS, low storage, lost network, process death | Tất cả regions/cohorts |
| End-to-end release canary | Binary available before min policy; help path; telemetry | Chắc chắn mọi client đã cập nhật |
| Security/privacy invariant | B không thấy A, server deny, idempotent receipt | Giao diện update đẹp |
| Accessibility/localization | VoiceOver/TalkBack, Dynamic Type, large text, strings | Backend compatible |

### 25.2. Những thử nghiệm không được bỏ qua

- **Version parsing:** `420 < 421`; `"2.10.0"` phải lớn hơn `"2.9.0"` nếu chính sách dùng semantic tuples; iOS `"1.2.10"` không tự ép thành `1.2`.
- **Policy invalid:** minimum 425 trong khi latest424; wrong channel; schemaVersion không hỗ trợ; stale signed config; clock rollback.
- **Version 420 + available:** immediate Android hoặc iOS store link; không cho unsafe upload khi chưa cài xong.
- **Version 420 + unavailable:** store/MDM/OS không nhận update; Help/Retry tồn tại; không endless modal.
- **Version 421–422:** vẫn chạy an toàn và có prompt khuyến nghị, không khóa app nếu không có lý do khác.
- **Version 424:** không nhắc lại, kể cả cached policy recommendation lỗi.
- **Offline:** staged proof không biến mất; old client không tự reconnect/send unsafe schema.
- **Account switch:** A logout/B login, update/download callback không đưa A proof vào UI B.
- **ACK-loss:** same operation chỉ một receipt, kể cả client cài binary mới.
- **Process death:** không mất transaction migration/outbox, foreground policy re-evaluate.
- **Rollout mismatch:** server min421 khi cohort chỉ thấy420 phải được cảnh báo/rollback config nếu an toàn.
- **Localization/a11y:** nút cập nhật, thử lại, liên hệ hỗ trợ, lý do và trạng thái mạng đọc được khi screen reader bật.

### 25.3. Evidence cần lưu trong CI/test lab

Một test `PASS` phải có actual run/build/OS/channel, installed version **đọc từ app thực**, update distribution eligibility và test assertion. Ví dụ status:
- `PASS`: app đã chạy scenario và assertions đúng.
- `FAIL_APP`: app mất proof hoặc gây loop.
- `FAIL_BACKEND`: API nhận unauthorized/mis-schema request.
- `BLOCKED_STORE`: release chưa có để kiểm actual update.
- `BLOCKED_DEVICE`: OS/device profile không có.
- `INCONCLUSIVE_INFRA`: mất mạng test lab, store propagation không xác định.
- `NOT_RUN`: chỉ có test plan hoặc unit code chưa chạy.

Không “PASS theo đáp án bài học”. Các test Play Core có thể cần internal app sharing và tài khoản Play; iOS Store test có thể đòi TestFlight/App Store availability. Khi thử offline, **nhánh mất mạng là một test có chủ đích**; khi infra service chết ngoài ý muốn, ghi BLOCKED/INCONCLUSIVE chứ không lẫn vào offline acceptance.

## 26. Ma trận 48 tình huống phiên bản quá cũ và yêu cầu cập nhật

Tất cả ca **UV-01…UV-48** bên dưới là **tình huống synthetic độc lập**, trừ khi chính dòng mô tả một timeline. Không gộp trạng thái/biên nhận của hai ca. Default fixture: cùng một platform/channel đã được kiểm, `min=421`, `recommended=423`, `latest=424`, client420, A/`org-1`/order73, B/`org-2`/order91, `proof-73` 18 MiB, `op-73` và một `BB-73`. Các ca đổi default sẽ nêu riêng.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **UV-01** | Android installed420; min421; Play update424 khả dụng | `REQUIRE_AVAILABLE`, server vẫn chặn unsafe upload |
| **UV-02** | iOS installed420; min421; App Store update424 khả dụng | Màn bắt buộc + mở App Store, không tự cài |
| **UV-03** | Installed421; min421; recommended423 | `RECOMMEND`, không full-screen block |
| **UV-04** | Installed422; recommended423 | `RECOMMEND`, dismissible nếu vẫn compatible |
| **UV-05** | Installed423; latest424 | `OPTIONAL` hoặc background prompt nhẹ theo policy |
| **UV-06** | Installed424; latest424 | `UP_TO_DATE`, không lặp prompt |
| **UV-07** | Installed425; stale policy latest424 | Không ép downgrade; refresh policy và kiểm compatibility |
| **UV-08** | Min425 nhưng latest424 cùng cohort | Policy invalid/rollout blocker; không giả store có bản425 |
| **UV-09** | Android `versionName=2.4.0` cho cả 420 và 421 | Dùng versionCode, không dùng versionName làm key |
| **UV-10** | iOS `CFBundleVersion="1.2.10"` | Comparator tuple hoặc unknown, không lexical/double |
| **UV-11** | Android `"420"` so lexical với `"39"` | Sai; parse/integrity verify, so số |
| **UV-12** | Android Play `UPDATE_AVAILABLE` nhưng immediate không allowed | Không ép start IMMEDIATE; xem flexible/store/support |
| **UV-13** | Android Play immediate user hủy | Vẫn hard gated với Help/Retry, không coi updated |
| **UV-14** | Android immediate in progress sau Activity recreate | Resume đúng Play state, tránh duplicate flow |
| **UV-15** | Android flexible download `DOWNLOADED` | Cho hoàn tất khi safe; chưa coi binary đã cài |
| **UV-16** | Android Play no update cho installer sideload | Provider/channel fallback; không giả Play available |
| **UV-17** | Android versionCode app mới không cao hơn installed | Play update không có; fix release sequencing |
| **UV-18** | Android testing bằng internal app sharing | Đúng app ID/signing/ownership, không dựa update priority unsupported |
| **UV-19** | Android device thiếu dung lượng để cài | Retain local proof, recovery instructions |
| **UV-20** | Android work-profile/MDM chặn install | Liên hệ admin, không silent sideload |
| **UV-21** | iOS openURL trả accepted | Chỉ mở listing, không chứng minh bản mới cài |
| **UV-22** | iOS return foreground mà installedBuild vẫn420 | Re-evaluate, vẫn gate, thêm Help/Retry |
| **UV-23** | iOS App Store phased release chưa tới auto-update | Kiểm manual eligibility/cohort, không bật gate sớm |
| **UV-24** | iOS user ở region chưa có 424 | Update unavailable; support/rollout correction |
| **UV-25** | iOS user ở iOS17, release mới chỉ hỗ trợ iOS18 | Không thể ép cài; old-OS recovery policy |
| **UV-26** | iOS TestFlight binary nhưng link App Store public | Wrong channel; chỉ dẫn đúng beta distribution |
| **UV-27** | iOS user mất Apple ID/store restrictions | Không yêu cầu password trong app; Help/Retry |
| **UV-28** | Android minSdk mới khiến thiết bị cũ không đủ | Compatibility/device support, giữ local state |
| **UV-29** | Mất mạng trước policy fetch, cache không có | `UNKNOWN_OFFLINE`, safe local, không giả hard gate mới |
| **UV-30** | Cached policy hết TTL, device clock lệch | Refresh, không dùng clock để mở unsafe server op |
| **UV-31** | Remote config từ Android internal track áp cho iOS | Reject wrong platform/channel |
| **UV-32** | Policy URL trỏ host không allowlisted | Không mở URL, security fallback |
| **UV-33** | Client header tự giả version424 | Server vẫn auth+schema/capability gate |
| **UV-34** | B token gọi order73 bằng client424 | Server 403 và app không hiện A |
| **UV-35** | App420 bị server trả `CLIENT_UPGRADE_REQUIRED` cho upload | Chặn upload, giữ outbox, UX update |
| **UV-36** | Server trả `401 UNAUTHORIZED` token hết hạn | Auth flow, **không** giả forced update |
| **UV-37** | Server trả `503 MAINTENANCE` | Maintenance/retry, không đổ cho binary cũ |
| **UV-38** | A staged proof18MiB trước prompt | File+owner+hash bền, không tự xóa |
| **UV-39** | User gỡ app để “cập nhật” khi còn proof chưa upload | Cảnh báo nguy cơ mất local sandbox; không khuyên uninstall |
| **UV-40** | Process kill giữa schema v3→v4 | Transaction recovery, không double-import |
| **UV-41** | v420 `op-73` pending → v424 resume | Giữ immutable operation ID, migrate protocol |
| **UV-42** | ACK server đã commit nhưng client mất | Reconcile `op-73`, đúng một `BB-73` |
| **UV-43** | A logout/B login giữa update | B không thấy proof/cache A, backend authorization riêng |
| **UV-44** | Bản mới crash sau update, schema đã migrate | Pause rollout/hotfix, không tự downgrade destructive |
| **UV-45** | Server min nâng trước khi store khả dụng | `REQUIRE_UNAVAILABLE` spike, incident/rollback nếu safe |
| **UV-46** | StoreOpen click rate cao, install count chưa có | Không gọi là successful updates |
| **UV-47** | 1000 active clients, 150 dưới min | 15% old-build exposure, không phải store availability |
| **UV-48** | 40 old clients bị require, 12 store unavailable | 12/40=30% blocked cohort, cần urgent triage |

### 26.1. Phân nhóm để test có owner

| Nhóm | Cases | Evidence |
| --- | --- | --- |
| Policy/version parsing | UV-01…UV-11 | Kotlin/JUnit, Swift/XCTest, invalid input |
| Android Play eligibility | UV-12…UV-20 | Play internal sharing/physical device |
| iOS App Store/cohort | UV-21…UV-27 | Store/TestFlight/OS/device proof |
| Offline/policy security | UV-28…UV-37 | Backend contract, cached policy, auth |
| Data durability/migration | UV-38…UV-44 | Local file+DB+backend assertions |
| Rollout/telemetry math | UV-45…UV-48 | Cohort availability and events |

**Lưu ý:** UV-47 và UV-48 dùng **hai tập dữ liệu độc lập** (1000/150 và 40/12). Không cộng thành 162 old clients trên 1040 vì không có bằng chứng hai tập cùng quần thể, thời điểm hay cohort.

### 26.2. Test matrix không thay quy trình ra quyết định

Một build được coi “đã kiểm logic update” không đồng nghĩa “đã xử lý an toàn dữ liệu ngoại tuyến”. Riêng các invariants A/B ownership và `op-73` receipt cần test **cả local app và backend**. Nếu phiên bản mới không thể cài trên máy cũ, **store eligibility blocker** là vấn đề sản phẩm/distribution; cố nhấn lại “Cập nhật” không tạo thêm khả năng cài đặt.

## 27. Bài thực hành: cứu người dùng Delivery đang mắc kẹt ở build420

### 27.1. Bộ dữ kiện để tự giải mà không cần tệp khác

Chính sách giả định cho **một cohort được phân phối bản mới**, có 4 số build đúng như bài:

~~~text
Android installed versionCode:    420
iOS installed CFBundleVersion:   "420"   # fixture numeric-build
Minimum supported online build:  421
Recommended build:               423
Latest available for cohort:     424

Owner A / org-1 → order73 / proof-73
Proof staged size: 18 MiB = 18,874,368 bytes
Immutable operation ID: op-73
Server expected receipt count: <=1, named BB-73
Owner B / org-2 → order91 ONLY
B GET /orders/73 → forbidden (403) regardless of app build
~~~

**D1 — Version decision:** ngưỡng trên có cùng platform/channel và verified policy trong nhánh D1. Device của user có bản mới available **trừ khi nhánh nói unavailable**. Bản 420 bị chặn upload do protocol cũ không an toàn; build421/422 còn tương thích nhưng được khuyên lên423; build423 là bản được hỗ trợ và mới chỉ thiếu 424 tùy chọn.

**D2 — Store distribution (mỗi case riêng):**
- **D2-A:** Android Play Core thấy `UPDATE_AVAILABLE`, `IMMEDIATE` allowed, installed420, app do Play phân phối.
- **D2-B:** Android `UPDATE_NOT_AVAILABLE` vì device/country/installer mismatch, installed420.
- **D2-C:** iPhone chạy iOS17, bản cập nhật424 trong case này nâng minimum OS thành iOS18, installed420; **không có bản thay thế phù hợp iOS17**.
- **D2-D:** iOS build424 trên public App Store đã publish và accessible cho thiết bị hiện tại; user mở link rồi quay về app cũ build420.

D2-A/B/C/D là **các thiết bị và thử nghiệm độc lập**; không áp một Play result của D2-A sang iPhone D2-D.

**D3 — Data safety (nhánh X và Y độc lập):**
- **X:** A staged `proof-73` 18 MiB local, `op-73` pending. Khi server vừa commit `op-73`, ACK mất. Client420 nhận policy mới và nâng lên424 trước lần reconcile; A vẫn active.
- **Y:** A staged proof, A logout, B login, callback ảnh A đến sau trong khi bản cập nhật đang được hỏi. Backend B không có quyền order73.
- **Z:** Device offline không thể lấy policy, có local cached policy đã hết TTL và outbox A còn pending; không có thông tin mới xác minh.

**D4 — Telemetry độc lập:**
- Cohort M: 1.000 active sessions, 150 sessions dưới minSupported.
- Cohort N: 40 sessions hard-blocked, trong đó 12 sessions không có update khả dụng.
- Không biết M và N có trùng thời gian/người dùng hay không; tính từng tỷ lệ riêng và **không cộng mẫu số**.

### 27.2. Hai mươi nhánh quyết định

| Nhánh | Input | Câu hỏi cần trả lời |
| --- | --- | --- |
| **P01 — D1** | Installed420/min421/store available | Policy/UX/API enforcement? |
| **P02 — D1** | Installed421/min421/recommended423 | Soft hay hard gate? |
| **P03 — D1** | Installed423/latest424 | Có được chặn mọi chức năng không? |
| **P04 — D1** | Installed424 | UX nào tránh spam prompt? |
| **P05 — D1** | API response `CLIENT_UPGRADE_REQUIRED` | Làm gì khác với HTTP 401? |
| **P06 — D2-A** | Android Play immediate allowed | Trình tự API và kiểm hậu cài đặt? |
| **P07 — D2-B** | Android update unavailable | Có được lặp immediate vô hạn không? |
| **P08 — D2-C** | iOS17, build424 cần iOS18 | Đường cứu hộ/không mất local data? |
| **P09 — D2-D** | iOS mở App Store rồi quay về app420 | Có được bỏ version gate? |
| **P10 — D3-X** | `op-73` server commit, ACK mất, update | Receipt count và cách reconcile? |
| **P11 — D3-Y** | A logout/B login trước callback A | UI/session authorization? |
| **P12 — D3-Z** | Offline, cached policy hết TTL | Safe fallback nào hợp lý? |
| **P13 — D3-X** | Proof size18MiB | Tính số byte và các dữ liệu phải giữ? |
| **P14 — D1** | Android/iOS cùng build number 420 | Có thể so hai platform bằng một policy global? |
| **P15 — D1** | Min thay thành425 nhưng latest424 cùng cohort | Lỗi gì và xử lý? |
| **P16 — D4-M** | 150/1000 sessions dưới min | Tỷ lệ old-build exposure? |
| **P17 — D4-N** | 12/40 hard-blocked không update được | Tỷ lệ require-unavailable? |
| **P18 — Distribution** | Server định nâng min trước store availability | Thứ tự rollout an toàn? |
| **P19 — Security** | Client giả header `X-App-Version: 424` | Server được tin header không? |
| **P20 — Release** | Build424 có unit PASS, iOS17 không cài và outbox migration NOT_RUN | GO/NO_GO cho hard gate toàn bộ? |

### 27.3. Bài nộp bổ sung

1. Vẽ máy trạng thái **policy unknown, optional/recommended, require-available, require-unavailable, updated**, gắn transition network/store/relaunch.
2. Viết contract `/mobile/compatibility` với `platform/channel/cohort`, TTL, policyRevision và error code tương thích với client420.
3. Tạo Kotlin/JUnit và Swift/XCTest cho build420/421/423/424, invalid min/latest và unreachable store.
4. Tạo backend test `B GET order73` bị 403 dù version header spoof.
5. Tạo end-to-end test `op-73` retry sau ACK loss: server đúng **một** `BB-73`.
6. Tạo migration test old DB v3→v4, file size/checksum, owner A, process kill.
7. Kiểm Play Core immediate/flexible trên eligible device và kiểm `clientVersionStalenessDays` chỉ khi có dữ liệu; đừng giả Play always available.
8. Với iOS, viết SwiftUI `openURL` và assertion **URL opening ≠ update installed**.
9. Thiết kế help page cho Android OS/Google Play unavailable và iOS17 không cài được version mới.
10. Thiết kế metric storeReturnStillOld và requireUnavailableRate, tách theo platform/channel/OS/region.
11. Mô tả rollout **binary publish → verify eligibility → recommend → server canary minSupported → expand**.
12. Viết rollback plan khi minSupported bị nhầm nhưng old protocol vẫn an toàn.
13. Viết security plan khi old protocol đã **không thể được mở lại**: support/recovery, không bypass server.
14. Thiết kế copywriting tiếng Việt với VoiceOver/TalkBack và screen sizes lớn; không chỉ một modal không nút Help.
15. Viết cảnh báo không uninstall khi có proof chưa upload, nhưng không bảo đảm 100% local data sau mọi failure.
16. Mô tả trường hợp MDM/enterprise app không dùng Google Play/App Store public.
17. Lập ma trận test tối thiểu **24/48 ca UV** với `actualStatus=NOT_RUN` trước khi chạy.
18. Thiết kế schema migration không phá khả năng upgrade qua nhiều versions.
19. Kiểm synthetic device iOS17+ không nhận update424 cần có route phù hợp; không đổi giả iOS18 thành actual installed.
20. Ra quyết định release khi còn privacy P0, missing migration evidence hoặc store unavailable.

### 27.4. Đáp án định hướng (không phải log thực thi)

| Nhánh | Hướng đáp án |
| --- | --- |
| **P01** | **REQUIRE_AVAILABLE**, giải thích, nút cập nhật; server deny unsafe upload, giữ local proof |
| **P02** | **RECOMMEND**; online còn tương thích, prompt có “Để sau” |
| **P03** | **OPTIONAL**, không chặn toàn bộ nếu không có nguy cơ mới |
| **P04** | **UP_TO_DATE**, không hiển thị update prompt |
| **P05** | Error version là compatibility, không thay auth; 401 xử lý authentication |
| **P06** | `AppUpdateInfo` → availability/allowed → start immediate; sau restart đọc installedBuild và policy |
| **P07** | **Không**; `REQUIRE_UNAVAILABLE` với Help/Retry, no infinite loop |
| **P08** | OS/support notice; safe offline owner-local, hỗ trợ migration/export có auth, không đề nghị uninstall |
| **P09** | **Không**; mở link không cài binary; app vẫn420 nên vẫn gate nếu min421 |
| **P10** | Reconcile immutable `op-73`, server chỉ **một `BB-73`**; không gửi operation ID mới |
| **P11** | Epoch/tenant guard, clear A UI cache, no proof A in B; backend B→73 403 |
| **P12** | `UNKNOWN_OFFLINE`, giữ outbox và chỉ safe local theo quyền, đợi policy mới; server bảo vệ khi reconnect |
| **P13** | 18×1.048.576 = **18.874.368 bytes**, giữ file/metadata/owner/hash/op ID |
| **P14** | **Không**; platform/channel builds là tuyến phát hành riêng, so theo protocol/capabilities nếu cần chung |
| **P15** | Invalid rollout policy (min425 > available424); chặn auto-publish, báo incident/rollback an toàn |
| **P16** | **150/1000 = 15%** active sessions dưới min; không là tỷ lệ update thất bại |
| **P17** | **12/40 = 30%** hard-blocked không cập nhật được, urgent cohort triage |
| **P18** | Build → test/publish store → verify availability → soft prompt → canary min → expand |
| **P19** | **Không**; client header giả được; server thực thi auth/tenant/schema/protocol |
| **P20** | **NO_GO** để bật hard gate toàn bộ; còn unsupported device/cohort và migration required tests NOT_RUN |

**Rubric chấm:** (a) phân biệt optional/recommended/required/unavailable (30%); (b) Android/iOS update APIs, OS/store availability (20%); (c) offline file/tenant/auth/idempotency (30%); (d) rollout/telemetry/tính toán/trung thực evidence (20%). **P0** sai quyền A/B hoặc tạo receipt trùng vẫn là **NO_GO** dù các phép version comparison đều đúng.

## 28. Runbook xử lý incident “cứ yêu cầu cập nhật nhưng store không có bản”

Một incident thực tế thường đến qua phản hồi: *“Delivery không cho gửi chứng từ; nhấn Cập nhật nhưng App Store/Google Play chỉ có nút Mở.”* Đây có thể là lỗi rollout **nghiêm trọng**, đặc biệt nếu còn ảnh chưa đồng bộ. Không tự kết luận “người dùng không biết thao tác”; cần đối chiếu **client, policy, store, OS và backend**.

### 28.1. Runbook 18 bước từ alert tới phục hồi

1. **Nhận diện triệu chứng và mức độ:** hard gate bị kẹt, soft prompt spam, mất file, auth fail hay OS unsupported? Ưu tiên P0 privacy/data loss.
2. **Ghi môi trường:** platform, installed build thực (`versionCode`/`CFBundleVersion`), OS/SDK, installer/channel, region/cohort, source release ID.
3. **Đọc policy hiện hành:** revision, `minSupported`, `recommended`, `latestForCohort`, effectiveAt, TTL, reason và operation scope.
4. **Kiểm logic policy:** minimum có lớn hơn latest không? Wrong platform/channel? JSON schema client cũ có đọc được không?
5. **Xác minh store availability:** Play `AppUpdateInfo` hoặc App Store listing/installable build trên **đúng cohort/device**; không chỉ quan sát máy của kỹ sư.
6. **Kiểm signing/package identity:** Play upload key/app package; iOS bundle ID, deployment target, distribution channel; không nhầm TestFlight/public.
7. **Xem rollout timeline:** binary đã approved/published lúc nào, canary/hard gate bật lúc nào; store propagation có đủ thời gian?
8. **Tách nguyên nhân:** `REQUIRE_UNAVAILABLE` do store/OS/config, hay lỗi app khi mở URL/Play API?
9. **Bảo vệ local data ngay:** hướng người dùng không gỡ app/xóa data; đảm bảo outbox/file không bị xóa bởi gate.
10. **Xem auth/tenant:** A logout/B login; không vì khôi phục app mà show proof A cho B.
11. **Kiểm server reason code:** 426 `CLIENT_UPGRADE_REQUIRED` khác 401/403/503; không mở lại unsafe protocol để có tỷ lệ prompt thấp.
12. **Xem telemetry:** requireUnavailableRate theo OS/region/store, stale prompt loops, migration failure và outbox backlog.
13. **Tạo reproduction:** cài signed build420 qua đúng kênh, policy min421, thử available và unavailable; không dùng debug sideload để chứng minh Play.
14. **Chọn biện pháp khẩn cấp:** rollback min policy **nếu old API còn an toàn**, hoặc publish/accelerate compatible update; với security vulnerability phải duy trì server deny.
15. **Hỗ trợ unable-to-upgrade:** Help/contact, MDM/old-OS recovery, export có phân quyền nếu sản phẩm cho phép.
16. **Kiểm lại client fix:** build424 installed thực, policy re-eval, DB migration/outbox `op-73`, session A/B, backend receipt duy nhất.
17. **Quyết định mở rollout:** monitor canary metrics, approval owner, no P0 data loss/privacy, store availability cohort verified.
18. **Postmortem:** root cause, policy guard/CI test thiếu, impact cohort, duration, artifact/protocol IDs, follow-up owner/deadline.

### 28.2. Bảng phân loại incident và quyết định

| Tình huống | Có thể nới min không? | Điều bắt buộc |
| --- | --- | --- |
| Min bật nhầm trước store availability, v420 protocol còn an toàn | **Có thể**, sau review | Rollback config, canary và kiểm dữ liệu |
| V420 upload cho phép lộ tenant A/B | **Không** cho unsafe upload | Server deny, cập nhật/fallback có kiểm quyền |
| iOS17 không cài release chỉ hỗ trợ iOS18 | Nới chỉ nếu v420 compatible/safe | Legacy support/migration/support UX |
| Store delisted do vấn đề phát hành | Không suy yes/no | Release engineering giải availability |
| Người dùng mất mạng | Không phải nguyên nhân để chặn local safe | Offline owner guard, retry/backoff |
| Policy JSON schema làm client420 crash | Cần fix compat endpoint/rollback | Không phá contract cũ, có test từ oldest supported client |
| Đã cài build424 nhưng vẫn thấy gate420 | Kiểm local state/cache/policy | Đọc installed binary thực, version parser và request-scoped server policy |
| DB migration từ v3 sang v4 failed | Không chữa bằng chỉ đổi min | Recovery transaction/backup, data correctness |
| Android Play Core immediate bị hủy | Server vẫn gate unsafe ops | Show Help/Retry, không vô hạn gọi flow |
| Backend duy trì v1/v2 an toàn | Có thể giữ grace period | Monitoring, capability fallback, planned sunset |

### 28.3. Mẫu báo cáo triage

~~~yaml
incident: "DELIVERY-UPDATE-LOOP-001"
status: "NOT_RUN"
platform: "ios"
distributionChannel: "app-store"
installedBuild: "420"
minimumSupportedBuild: "421"
latestForCohort: "424"
policyRevision: "compat-2026-12-15-01"
deviceOS: "iOS17 synthetic"
availableUpdate: "UNKNOWN"
storeAttemptOutcome: "NOT_OBSERVED"
pendingProofCountBucket: "1-5"
serverProtocolSafety: "REQUIRES_VERIFICATION"
accountLeakCheck: "NOT_RUN"
backendIdempotencyCheck: "NOT_RUN"
chosenMitigation: "UNDECIDED"
owner: "release-engineering"
evidenceUri: null
~~~

Mẫu trên chỉ là **dữ kiện giả**, không phải sự cố đã xảy ra. Trong incident thật chỉ được chuyển `NOT_RUN` sang `PASS`/`FAIL` sau khi có raw evidence, và không lưu proof image hay bearer token vào YAML/tracker.

## 29. Anti-pattern, an toàn trải nghiệm và checklist phát hành

### 29.1. Các sai lầm nguy hiểm

| Anti-pattern | Vì sao sai | Phương án đúng |
| --- | --- | --- |
| Cứ có release mới là ép cập nhật toàn bộ | Không dựa trên protocol/security need | Soft prompt mặc định nếu còn compatible |
| Backend minSupported cao hơn store build | Người dùng không có đường nâng | Verify cohort availability trước rollout |
| So `versionName` lexical | `2.10.0` vs `2.9.0` sai | Numeric build/validated tuple |
| So Android versionCode với iOS CFBundleVersion toàn cục | Hai tuyến phát hành độc lập | Platform/channel-specific policies |
| Client version header là security proof | Header giả được | Auth/schema/capability check server |
| Chặn mọi thao tác offline khi policy timeout | Người dùng bị khóa khỏi dữ liệu staged | Owner-safe local mode và retry |
| Cache expired được coi như policy mới “must update” | Kết luận không có evidence | Unknown/offline state, refresh |
| Một modal không có Help/Retry | Người dùng bị bế tắc | Recovery path rõ và accessibility |
| Loop tự mở Play immediate ở `onResume` | Mệt mỏi và có thể vô hạn | Resume đúng flow + backoff/UX state |
| Flexible tải 100% ⇒ gỡ gate | Chưa install/relaunch | Verify installed binary sau install |
| iOS `openURL` thành công ⇒ đã cập nhật | Chỉ mở listing | Recheck `CFBundleVersion` khi app trở lại |
| Dùng `SKStoreProductViewController` như silent installer | API không có quyền cài binary | App Store-controlled update |
| Cho user gỡ app để “cập nhật cho sạch” | Có thể mất proof unsynced | Không gỡ, hỗ trợ nâng đúng kênh |
| Cập nhật xóa outbox cũ | Mất công việc/đối soát | Durable schema migration |
| Retry tạo operation ID mới | Có thể sinh duplicate receipt | Immutable `op-73` + backend dedup |
| Cache thumbnail A xuất hiện khi B login | P0 privacy | Tenant+epoch guard và auth |
| Server trả 403 rồi client hiển thị “Cập nhật” | Che quyền truy cập sai | Phân loại auth/authorization |
| Rollback DB schema bằng downgrade binary | Có thể corrupt data | Forward migration/hotfix, recovery |
| Treat App Store phased auto rollout là mọi người đã được update | Eligibility/adoption khác nhau | Per-cohort verification |
| Sideload Android APK thay Play production update | Sai installer/signing, risk security | Official distribution path |
| Store URL lấy nguyên xi từ remote JSON | Open redirect/phishing | Allowlist HTTPS package/app ID |
| Quá nhiều update prompts mỗi foreground | User fatigue/abandonment | TTL, backoff, dismissible where safe |
| Thiếu accessibility/trợ giúp offline | Người dùng khó thoát gate | TalkBack/VoiceOver/Dynamic Type |
| Gửi raw order/customer IDs trong update telemetry | Privacy leak | Aggregate/bucket/opaque IDs |
| Dùng uptake rate toàn cầu để kết luận không có blockers | Che OS/region bị kẹt | Segment by cohort/platform/channel |
| Thấy tỷ lệ StoreOpen 90% ⇒ install 90% | Intent khác actual install | Installed build observation |
| Tuyên bố 100% QA vì pure unit tests PASS | Không test Play/App Store/device | Multitier E2E and rollout validation |
| Bật kill switch để nhận lại protocol bị exploit | Mở lại lỗ hổng | Keep server deny, provide secure recovery |
| Dùng app update UI thay server auth | Client bị bypass | Server-enforced ownership/schema |
| Copy policy mới khiến old client parse crash | Compatibility endpoint không được versioned | Old-client contract tests |

### 29.2. Checklist thiết kế UX

- [ ] Tiêu đề rõ: “Có phiên bản mới”, “Cần cập nhật”, hoặc “Chưa thể cập nhật” đúng thực tế.
- [ ] Giải thích lý do thật: độ tương thích/độ an toàn/tính năng, không đe dọa sai sự thật.
- [ ] Ngôn ngữ và localization rõ, hỗ trợ TalkBack/VoiceOver, Dynamic Type, text scaling.
- [ ] Nút “Cập nhật” chỉ đưa tới **đúng app store/product/kênh**.
- [ ] “Để sau” nếu cập nhật không bắt buộc theo policy.
- [ ] “Thử lại” và “Trợ giúp” khi store unavailable/OS không tương thích.
- [ ] Không buộc đăng nhập lại Apple/Google ngay trong app hoặc cung cấp mật khẩu cho app.
- [ ] Không loop prompt khi người dùng vừa cancel/return from store.
- [ ] Không tự coi user click/StoreOpen là đã cài.
- [ ] Giữ nhãn pending data: chưa upload, vẫn lưu, có nguy cơ mất nếu gỡ app.
- [ ] Khi offline, cung cấp local safe mode có owner isolation theo threat model.
- [ ] Không render ảnh/đơn A sau khi B đăng nhập, kể cả trong update overlay.
- [ ] Màn hình có đường thoát hợp pháp cho trường hợp máy không thể cập nhật.

### 29.3. Checklist kỹ thuật client/server

- [ ] Installed build đọc từ binary thực, không từ user input/remote override.
- [ ] So sánh ngưỡng theo platform/channel/release sequence, không lexical.
- [ ] Policy schema có `revision`, TTL, reason, operation scope, client compatibility.
- [ ] Kiểm min/recommended/latest và actual store eligibility theo cohort.
- [ ] Backend vẫn xác thực auth/tenant, idempotency, protocol/schema.
- [ ] `CLIENT_UPGRADE_REQUIRED` riêng với `UNAUTHORIZED/FORBIDDEN/MAINTENANCE`.
- [ ] Client không dùng cached policy hết hạn như một server authorization token.
- [ ] Android Play Core có availability/type allowed checks, cancel/resume/flexible completion.
- [ ] Android non-Play/MDM/old OS có recovery.
- [ ] iOS App Store link đúng app và returned foreground build check.
- [ ] iOS deployment target, TestFlight, region, phased release được tính.
- [ ] Local file/DB/outbox migration an toàn qua process kill và thiếu dung lượng.
- [ ] Proof18MiB hash/size, account owner và immutable `op-73` được giữ.
- [ ] Server retry `op-73` chỉ tối đa một `BB-73`.
- [ ] App cũ và mới cùng tồn tại theo server compatibility plan trước sunset.
- [ ] Rollout min policy sau khi binary available, có canary/rollback.
- [ ] Monitoring `requireUnavailableRate`, update loop, migration, pending outbox.
- [ ] Negative cases old OS, no store, 401/403, spoof header, offline đã chạy.
- [ ] Bất kỳ P0 privacy/data loss nào cũng chặn mở rộng rollout.
- [ ] Test results `NOT_RUN/BLOCKED` không được ghi thành `PASS`.

### 29.4. Checklist support và incident response

- [ ] Có bài hướng dẫn cho người dùng không cập nhật được trên Play/App Store.
- [ ] Có đường liên hệ hỗ trợ khi old OS/MDM/store account bị hạn chế.
- [ ] Có thông báo **không gỡ ứng dụng** khi có công việc chưa đồng bộ.
- [ ] Có giải pháp account-verified recovery, không xuất dữ liệu nhạy cảm công khai.
- [ ] On-call biết rollback policy khi old protocol còn an toàn.
- [ ] Khi old protocol có vulnerability, server deny vẫn còn dù UX cần sửa.
- [ ] Có tracking impacted cohorts và adoption sau sửa.
- [ ] Có hồ sơ audit: ai thay policy, policyRevision, thời gian, release availability.
- [ ] Không kết luận “đã sửa” từ build mới chưa được cài thử trên nhóm bị ảnh hưởng.
- [ ] Bài Markdown này là **bước viết tài liệu**, chưa chạy test device/store, chưa QA học thuật STEP6.

### 29.5. Trách nhiệm liên nhóm

| Nhóm | Trách nhiệm |
| --- | --- |
| Mobile Android | Play Core update flows, versionCode, offline storage, Activity lifecycle |
| Mobile iOS | App Store link/CFBundleVersion, scene lifecycle, migration, accessibility |
| Backend/API | Protocol capability, minSupported safety, auth/tenant, idempotency |
| Release engineering | App Store/Play availability, phased rollout, immutable builds, rollback policy |
| QA | Old-build devices, negative eligibility, offline data/migrations, tenant regression |
| Support | Old OS/MDM/unavailable update paths, data retention communication |
| Security/privacy | Old-protocol risk, authorization, store URL allowlist and telemetry retention |
| Product | Quyết định hard vs soft gate, grace period, support commitments, severity |

Nếu release engineering đổi minSupported từ 421 sang 424 trong lúc App Store chỉ có 423 cho iOS17, **không** để mobile team xử lý bằng nút retry vô hạn. Phải giải bài toán **tương thích và phân phối** ở chính nơi gây ra.

## 30. Nguồn chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Android — version metadata, Google Play In-App Updates và thử nghiệm

- Android Developers — [In-app updates overview](https://developer.android.com/guide/playcore/in-app-updates): điều kiện hỗ trợ và sự khác nhau giữa **flexible** và **immediate**.
- Android Developers — [Support in-app updates (Kotlin/Java)](https://developer.android.com/guide/playcore/in-app-updates/kotlin-java): `AppUpdateManager`, `AppUpdateInfo`, `UpdateAvailability`, `isUpdateTypeAllowed`, `startUpdateFlowForResult`, `completeUpdate` và resume.
- Android Developers — [Test in-app updates](https://developer.android.com/guide/playcore/in-app-updates/test): internal app sharing, điều kiện cài đặt theo Play, application ID/signing, versionCode tăng và giới hạn priority testing.
- Android Developers — [PackageInfo](https://developer.android.com/reference/android/content/pm/PackageInfo): `versionName`, `versionCode` deprecated từ API28, `getLongVersionCode()`.
- Android Developers — [Meet Google Play target API level requirement](https://developer.android.com/google/play/requirements/target-sdk): chính sách target API phát hành mới, **khác** min app version hỗ trợ theo backend; cần kiểm năm/thiết bị/kênh.
- Android Developers — [Android App Bundle](https://developer.android.com/guide/app-bundle): AAB và phân phối APK phù hợp thiết bị.
- Android Developers — [WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): lưu tác vụ bền/đúng lifecycle; cập nhật app không thay nhu cầu idempotency server.
- Android Developers — [App data backup](https://developer.android.com/identity/data/autobackup): các giới hạn và chính sách backup; không giả chứng từ pending được sao lưu một cách mặc định.

### 30.2. Apple — phiên bản build, App Store và trải nghiệm cập nhật

- Apple Developer — [CFBundleVersion](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleversion): build iteration, format gồm số và dấu chấm.
- Apple Developer — [CFBundleShortVersionString](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleshortversionstring): version người dùng thấy, khác build number.
- Apple Developer — [Bundle configuration](https://developer.apple.com/documentation/bundleresources/bundle-configuration): các Info.plist keys và MinimumOSVersion.
- Apple Developer — [Bundle.object(forInfoDictionaryKey:)](https://developer.apple.com/documentation/foundation/bundle/object%28forinfodictionarykey%3A%29): đọc metadata app đã cài.
- Apple Developer — [SwiftUI OpenURLAction](https://developer.apple.com/documentation/swiftui/openurlaction): mở URL theo tác vụ người dùng, callback không xác nhận app đã được cập nhật.
- Apple Developer — [SKStoreProductViewController](https://developer.apple.com/documentation/storekit/skstoreproductviewcontroller): trình bày App Store product page, không phải silent installer.
- Apple Developer — [App Store Connect platform version information](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information): release options/phased automatic updates, khác tình trạng app đã cài.
- Apple Developer — [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): trải nghiệm app hoạt động đúng như mô tả, không lạm dụng yêu cầu tải/cài không phù hợp.
- Apple Developer — [TestFlight](https://developer.apple.com/testflight/): kênh beta, cần phân biệt public App Store distribution.
- Apple Developer — [Xcode Testing](https://developer.apple.com/documentation/xctest): XCTest/XCUITest và kiểm thử trên môi trường phù hợp.

### 30.3. Lưu ý về chính sách và ranh giới kiến thức

- **`minSupportedBuild`, `recommendedBuild` và `CLIENT_UPGRADE_REQUIRED` là thiết kế backend của Delivery**, không phải tên API bắt buộc của Apple/Google.
- **HTTP 426** có thể được sử dụng trong hợp đồng cụ thể nhưng không đồng nghĩa mọi client/stores tự xử lý app update; error code nghiệp vụ vẫn quan trọng.
- Android Play Core update eligibility chịu điều kiện provider, kênh, signer, app account, versionCode. Nếu conditions không được đáp ứng, app phải có đường khác; không tuyên bố Play Core “always works”.
- iOS App Store link/StoreKit product page **không trao quyền tự cài IPA** cho app và callback mở URL không báo version installation.
- **Target SDK requirement** của Google Play khác với **minimumSupportedBuild** của backend; một app có targetSdk cũ có thể bị hạn chế phân phối tới users mới nhưng không có nghĩa tất cả máy đang cài lập tức bị OS buộc cập nhật. Khi cập nhật tài liệu này nên đối chiếu quy tắc có hiệu lực tại thời điểm phát hành.
- **Apple phased release** ảnh hưởng automatic updates, không nên giả một máy đã có binary chỉ vì bản update được approved.
- Support/backup/migration phụ thuộc app sandbox và security/storage design thật; không cam kết dữ liệu khách được khôi phục sau uninstall/factory reset.
- Những giả định của bài như build420/421/423/424, tenant A/B, proof18MiB, iOS17→18 và tỷ lệ 150/1000, 12/40 là **fixtures**, chưa có log thực.

### 30.4. Câu hỏi tự đánh giá

1. Tại sao cập nhật được khuyến nghị không nên mặc định trở thành hard gate?
2. `minimumSupportedBuild` khác `latestAvailableBuild` về mục đích nào?
3. Vì sao cần xét `channel/cohort/device OS` khi xác minh bản có thể cài?
4. Khi `min=421`, `recommended=423`, `latest=424` thì build420 được xử lý ra sao?
5. Trong cùng policy, build422 là recommended hay required?
6. Vì sao `versionName="2.4.0"` không đủ so sánh hai builds Android?
7. `CFBundleVersion="1.2.10"` có thể parse bằng `Double` hoặc lexical string order đúng không?
8. Trên Android, immediate update có thể thất bại/hủy không?
9. Flexible update `DOWNLOADED` có tự chứng minh app mới đang chạy không?
10. Khi app được sideload, có nên giả Play Core luôn hiện update không?
11. iOS `openURL` đã accepted có chứng minh người dùng cài xong binary mới không?
12. Nếu iOS17 không cài được build mới iOS18+, UX và backend phải làm gì?
13. Server có thể tin `X-App-Version: 424` client gửi để bỏ qua auth/protocol checks không?
14. Khi server trả 401 hoặc B gọi order73 bị 403, có nên hiện “Bắt buộc cập nhật” không?
15. Làm sao giữ `op-73` sau client upgrade để tránh duplicate receipt?
16. Khi A logout/B login, callback ảnh A đến sau thì phải xử lý thế nào?
17. Tại sao hard gate min424 trước khi store publish build424 là lỗi thiết kế?
18. `150/1000` và `12/40` có thể cộng thành một tỷ lệ không?
19. Việc user nhấn nút cập nhật phản ánh `StoreOpen` hay `UpdateInstalled`?
20. Khi old protocol thật sự không an toàn, có thể rollback min và mở lại server endpoint chỉ để hết prompt không?

**Hướng tự đối chiếu:** (1) chỉ nên hard gate khi tương thích/bảo mật cần thiết; (2) chặn giao thức vs bản có thể cài; (3) store rollout và OS eligibility; (4) require, kiểm store availability; (5) recommend/dismissible nếu compatible; (6) nhãn người dùng khác số build; (7) không, cần validated tuple hoặc release sequence; (8) có; (9) không, cần install/relaunch; (10) không; (11) không; (12) safe offline/support/migration và không mở unsafe API; (13) không; (14) không, tách authentication/authorization; (15) immutable idempotency key và reconcile; (16) owner/epoch guard; (17) update unavailable hard-lock; (18) không, hai cohorts độc lập; (19) StoreOpen, không Installed; (20) không, cần server safety và secure recovery.

### 30.5. Mười nguyên tắc cần nhớ

1. **Phiên bản quá cũ được xác định theo khả năng tương thích**, không chỉ vì có số build mới.
2. **Backend thực thi hợp đồng an toàn và quyền tài khoản**; client UI chỉ hướng dẫn.
3. **Minimum, recommended và latest là ba khái niệm khác nhau**.
4. **Store availability theo cohort mới quyết định có đường update hữu dụng**.
5. **Android Play Core flexible/immediate không thay server-side safety**.
6. **iOS App Store link không cài lại binary thay người dùng**.
7. **Cập nhật app không được xóa outbox/proof staged hoặc đổi operation ID**.
8. **Không cho A data xuất hiện trong B session**, ngay cả ở update/callback path.
9. **Phát hành bản cập nhật trước, verify khả dụng rồi mới nâng ngưỡng**.
10. **Khi không thể cập nhật, cần Help/Retry/safe fallback**, không một vòng lặp “Cập nhật ngay” bất tận.

**Kết luận:** xử lý phiên bản cũ là phối hợp **sản phẩm + backend + phân phối ứng dụng + local storage**, chứ không phải một biểu thức `if (version < min) showDialog()`. Server phải giới hạn các thao tác/giao thức không còn an toàn; client phải phân biệt **được khuyến nghị**, **phải cập nhật nhưng có bản**, **phải cập nhật mà chưa có bản** và **chưa xác minh được vì offline**. Android có Google Play In-App Updates `FLEXIBLE/IMMEDIATE` với eligibility và lifecycle riêng; iOS dùng App Store/Xcode/TestFlight/MDM channel phù hợp và recheck binary khi người dùng quay lại. Một rollout đúng luôn xét **khả năng cập nhật của cohort trước khi nâng min**, bảo toàn **chứng từ ngoại tuyến 18 MiB, owner A/B và idempotent `op-73`**, có giám sát và lối hỗ trợ khi OS/region/store chưa cho phép. Những ca và đoạn code trong bài là **thiết kế/tự luyện**, chưa phải kết quả kiểm thử thực tế trên store, thiết bị, backend hay QA học thuật STEP 6.

