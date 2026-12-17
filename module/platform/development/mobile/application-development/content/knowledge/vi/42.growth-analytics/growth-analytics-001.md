# Thiết kế sự kiện cài đặt, mở lần đầu và kích hoạt với phiên bản ứng dụng, kênh và định nghĩa chuyển đổi nhất quán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lượt tải/cài đặt theo cửa hàng**, **app instance**, **first open quan sát được**, **session**, **đăng ký/đăng nhập**, **kích hoạt có giá trị** và **người dùng quay lại**; không lấy một sự kiện làm đại diện cho toàn bộ phễu.
2. Soạn **từ điển sự kiện** có tên, định nghĩa hành vi, điều kiện ghi, thuộc tính, thời gian, định danh, quyền thu thập, nguồn phát và người chịu trách nhiệm cho `first_open_observed` và `activation_qualified`.
3. Mô tả vì sao client **không thể tự biết chắc mọi lượt cài từ App Store/Google Play**, đặc biệt khi cài lại, khôi phục thiết bị, chuyển máy, cài ngoài store, preinstall và thiếu quyền attribution.
4. Xây một **định nghĩa cohort và conversion window ổn định**, ví dụ “tỷ lệ app instances first-open hoàn tất biên bản đầu tiên được lưu bền trong 72 giờ”.
5. Phân biệt **activation local đã xác minh** với **server-confirmed sync**, cho phép app offline vẫn có bước giá trị đầu tiên nhưng không gọi request chưa ACK là đồng bộ thành công.
6. Thiết kế khóa `event_id`, `app_instance_id`, `session_id` và quan hệ tới account theo **mục đích đo**, bảo đảm dedup/retry mà không nối danh tính người dùng trái quyền.
7. Xác định version từ **Android `versionName/versionCode`** hoặc iOS `CFBundleShortVersionString/CFBundleVersion`**, phân biệt **phiên bản tại first open**, tại activation và tại thời điểm ingest.
8. Thiết kế thuộc tính **platform, distribution channel, acquisition channel, campaign, attribution quality, environment**; xử lý `organic`, `paid`, `unknown` và `unattributed` không làm sai sự thật.
9. Giải thích ranh giới attribution trên Android/iOS, bao gồm **Play Install Referrer khi phù hợp**, store aggregate reporting, attribution APIs được Apple hỗ trợ, ATT/IDFA khi áp dụng và quy tắc **không fingerprinting** để lách privacy.
10. Chọn thời điểm ghi `event_time`, `received_at`, `first_open_at`, `activation_at` và cửa sổ dữ liệu có **múi giờ UTC, offline queue, lateness và clock skew**.
11. Thiết kế **event outbox bền, gửi lại có idempotency, dedup trên backend**, chống ghi hai activation khi activity/scene tạo lại, retry hoặc người dùng mở từ deep link.
12. Xây pipeline **schema validation, raw event quarantine, canonical event, cohort fact và versioned metrics**, giữ lại `definition_version` khi quy tắc kích hoạt thay đổi.
13. Tính conversion theo **cùng đơn vị đếm** (app instance hoặc user được phép), cùng điều kiện eligibility, cùng cửa sổ quan sát và nguồn attribution; tránh trộn installs theo store với opens theo SDK.
14. Hiểu **denominator drift**, missing consent, device/OS mix, cross-platform duplicate, attribution window khác nhau, Simpson’s paradox và việc tăng conversion tổng chưa chứng minh causal uplift.
15. Kiểm **dữ liệu âm**: user không có consent, chỉ xem splash, từ chối quyền, mất mạng, process death, đổi tài khoản, pending file bị xóa, lỗi telemetry, thời gian máy sai.
16. Xây dashboard mobile growth theo **platform, app build, acquisition channel, cohort date, OS/device group, activation step**, kèm nguồn/mẫu số/freshness và chính sách bảo mật.
17. Thiết kế QA trên Android/iOS cho các phát hành có minification, background tasks, offline storage, App Store/TestFlight hoặc Google Play/internal/closed testing mà không lẫn dữ liệu test vào production.
18. Hoàn thành tình huống có số liệu giả định, kiểm một ma trận **64 ca thử**, **16 điều kiện nghiệm thu**, bài tập độc lập và runbook điều tra số conversion bất thường.

Bài thuộc chương **Đo tăng trưởng di động** của module **MOBILE_APPLICATION_DEVELOPMENT**, trong bối cảnh thiết kế, kiểm thử và phát hành app Android/iOS, SDK gốc, vòng đời ứng dụng, quyền, lưu trữ offline, công việc nền và đánh giá khi nào giải pháp đa nền tảng phù hợp. Đo tăng trưởng **không tách khỏi tính đúng đắn của sản phẩm**: nếu telemetry ghi “kích hoạt” khi biên bản offline chưa được lưu, chỉ số cao hơn nhưng sản phẩm không tốt hơn.

> **Nguyên tắc:** *Một conversion rate chỉ có ý nghĩa sau khi thống nhất “ai được tính ở mẫu số”, “điều gì là thành công”, “trong bao lâu”, “dùng phiên bản/kênh nào” và “những ai không được quan sát vì privacy hoặc dữ liệu đến muộn”.*

**Giới hạn và giả định:** Google Play, App Store Connect, Firebase/analytics SDK, Play Install Referrer và các API attribution có thể đổi điều kiện, độ chi tiết, giới hạn và cách gọi theo thời gian. Bài nêu **mô hình kỹ thuật và mẫu dữ liệu minh họa**, không khẳng định đã truy vấn một dashboard, chiến dịch hoặc công cụ attribution thật. Tất cả IDs, app records, ngày và số liệu thực hành bên dưới **đều synthetic** và không đại diện population production.

## 1. Tình huống xuyên suốt: FieldOps Mobile đo kích hoạt đầu tiên

### 1.1. Sản phẩm và câu hỏi kinh doanh

**FieldOps Mobile** là ứng dụng Android/iOS cho kỹ thuật viên tiếp nhận công việc, chụp ảnh, tạo biên bản và lưu offline. Đội marketing hỏi: “Tuần ra mắt mới, có bao nhiêu người tải app và bao nhiêu người **thực sự tạo được biên bản đầu tiên** trong 72 giờ?”

Sự kiện `app_opened` không trả lời câu hỏi đó. Một người có thể:

- Cài ứng dụng nhưng không mở.
- Mở splash rồi thoát trước màn chính.
- Cho phép analytics sau vài ngày.
- Đăng nhập nhưng không tạo công việc.
- Hoàn tất biểu mẫu và lưu vào local database khi offline.
- Đồng bộ thành công với backend nhiều giờ sau.
- Cài lại app hoặc dùng cả Android và iOS.

Để trả lời đúng, đội phải thống nhất **đơn vị phân tích** và **milestone có giá trị** thay vì gom mọi lần mở thành activation.

### 1.2. Chốt quy tắc cho tình huống

Trong bài, chọn **mỗi app instance đủ điều kiện được quan sát một lần** làm đơn vị. `app_instance_id` là ID ngẫu nhiên được tạo lúc app được khởi tạo theo policy của sản phẩm; nó **không phải** Apple ID, Google Advertising ID, Android ID, serial, email hay định danh bền qua các lần gỡ/cài.

**First open quan sát được:** lần đầu app đưa người dùng vào trải nghiệm có thể tương tác **và được phép ghi analytics** trên instance đó. Khi không có quyền thu, không gửi `first_open_observed`. Sau khi người dùng cho phép ở ngày khác, sự kiện quan sát đầu tiên được đánh dấu **`analytics_first_observed_open`**, không retroactively gọi đó là open ngày cài nếu chính sách không cho phép lưu/gửi sự kiện trước consent.

**Activation (local qualified):** lần đầu một app instance **tạo một biên bản đủ điều kiện và transaction lưu local durable commit thành công**, có ID/owner và chưa bị lỗi validation. Biên bản chưa sync vẫn có giá trị cho workflow offline. Không ghi activation khi người dùng chỉ mở màn form hoặc thao tác Save thất bại.

**Activation confirmed (server):** cột mốc khác khi backend **xác nhận cùng operation/owner** đã được commit. Không gọi activation local là upload complete.

**Conversion chính:** tỷ lệ app instances thuộc cohort first-open quan sát được có ít nhất một `activation_qualified` hợp lệ **trong 72 giờ**, tính bằng **event occurred time** và cửa sổ đủ trưởng thành.

### 1.3. Bộ dữ liệu minh họa nhất quán

| Trường | Giá trị synthetic | Giải thích |
| --- | --- | --- |
| Case/run | `fieldops-acquisition-2026w49` | Fixture đào tạo |
| Cohort | **01/12 đến hết 07/12/2026 UTC** | Các first-open trong khoảng |
| Conversion window | **72 giờ từ first-open** | Dựa event time |
| Android app ID | `com.example.fieldops` | App minh họa |
| iOS Bundle ID | `com.example.fieldops` | App minh họa, không là store record thật |
| Android builds | `4.2.0 (420100)`, `4.2.1 (420101)` | versionName + versionCode |
| iOS builds | `4.2.0 (120)`, `4.2.1 (121)` | marketing + CFBundleVersion |
| Android first-open app instances | **1.200** | Denominator Android |
| Android activated ≤72h | **410** | First local qualified |
| iOS first-open app instances | **800** | Denominator iOS |
| iOS activated ≤72h | **230** | First local qualified |
| Tổng instances quan sát | **2.000** | 1.200 + 800 app instances, không phải unique humans |
| Tổng activation ≤72h | **640** | 410 + 230 |
| Dữ liệu offline QA | **36 biên bản, 9 ảnh pending** | Fixture để test trigger |
| Job mẫu | `JOB-OPS-042`, revision `3` | Không dùng dữ liệu thật |
| Operation mẫu | `OP-OPS-042-1` | Idempotent sync |
| Tenant/user A | `TENANT-NORTH/TECH-A` | Chủ dữ liệu thử |
| Tenant/user B | `TENANT-SOUTH/TECH-B` | Negative access |

Các giá trị **activation** là milestone local durable đã được xác minh trong mô hình, **không phải đã sync thành công**. Các số theo kênh và build được triển khai ở phần sau là **hai phép phân loại riêng trên cùng tổng**, không có bảng giao nhau theo `channel × build`; không suy ra số ở từng ô kết hợp nếu không có dữ liệu.

### 1.4. Các câu hỏi cần phân biệt

1. Store báo 1.450 downloads/installs Android mà SDK chỉ thấy 1.200 first opens thì **250 còn lại có phải tất cả đã bỏ app không?**
2. User cài lại làm tăng `app_instance_id` có phải user mới không?
3. iOS first-time download report và Android installs có dùng cùng definition không?
4. App 4.2.0 mở lần đầu nhưng update 4.2.1 rồi mới kích hoạt: gán activation cho build nào, cohort nào?
5. Người mở ngày 07/12 lúc 23:50 UTC thì cần chờ đến bao giờ để đánh giá đủ 72 giờ?
6. Nếu app chưa có analytics consent thì denominator có đại diện toàn bộ người tải không?
7. Offline save local thành công nhưng server ACK tới hôm sau: đã activation chưa, đã sync chưa?
8. Một request được gửi lại ba lần phải đếm bao nhiêu `activation_qualified`?

### 1.5. Ba lời hứa của đội phân tích

**Không tạo số mới khi thiếu dữ liệu.** Nếu không có quyền attribution, channel là `unknown/unattributed` thay vì suy ra organic. Nếu không có first-open event hợp lệ, không đo “install→first-open conversion” bằng cách trộn hai dashboards. Nếu chưa đủ 72 giờ/late-arrival watermark, không gọi cohort đã mature.

## 2. Install, first open, sign-in và activation không đồng nghĩa

### 2.1. Các nấc trong hành trình

~~~mermaid
flowchart TD
    IMP["Ad/store listing impression"] --> CLICK["Store visit/click"]
    CLICK --> STORE["Store download/install aggregate"]
    STORE --> OPEN["First observed interactive open"]
    OPEN --> ONBOARD["Onboarding/permission decisions"]
    ONBOARD --> SIGNIN["Account authentication"]
    SIGNIN --> SAVE["First valid job saved durably offline/online"]
    SAVE --> ACK["Server-confirmed sync for same operation"]
    ACK --> VALUE["Repeat useful outcome and retention"]
~~~

Không phải mọi user đi qua đúng thứ tự này: có deep link, anonymous mode, import data, preinstall, guest flow, offline activation hoặc app chuyển giữa thiết bị. Sơ đồ minh họa **milestones** chứ không là bảo đảm mọi sự kiện sẽ được quan sát.

### 2.2. Install/download theo store là nguồn riêng

Google Play Console và App Store Connect có analytics về tải/cài đặt/first-time downloads/redownloads/units tùy sản phẩm và metric definition. Đó thường là **reporting của store với population, filtering, thiết bị, account hoặc time windows riêng**.

Ứng dụng **không nhận một callback đáng tin, đồng nhất Android/iOS** mỗi khi có một lượt store download; code chỉ chạy khi app được mở/OS khởi tạo những thành phần nhất định. Vì vậy:

- Store installs/downloads **không** bằng `first_open_observed`.
- Một bản cập nhật **không** phải một cài đặt mới theo metric growth của bạn.
- Cài lại có thể tạo app instance mới dù người thật không mới.
- Một app tải về nhưng không launch sẽ **không có client first-open event**.
- Các totals khác nhau không nhất thiết do instrumentation bug.

### 2.3. First open cần quy ước chính xác

Một sự kiện `first_open_observed` chỉ nên phát một lần cho mỗi analytics-eligible app instance khi đạt định nghĩa UX rõ: ví dụ **màn đầu tiên sẵn sàng tương tác sau splash/initial checks**, không chỉ `Application.onCreate`, `Activity.onResume` hay `scenePhase.active` (các callback này có thể chạy nhiều lần và trước khi user nhìn thấy gì).

Nếu crash xảy ra trước mốc first-open, user có thể bị loại khỏi cohort dù thực sự đã launch: đó là **survivorship bias/coverage limitation**. Dùng diagnostics riêng cho startup failures, không bí mật đổi first-open definition giữa kỳ.

### 2.4. Session và open khác nhau

`session_started` thường là lần bắt đầu một phiên tương tác theo timeout/lifecycle definition. Một app instance có nhiều sessions; một session có thể mở nhiều screens. Không dùng tổng `sessions` làm denominator khi conversion target là **instances hoàn thành một activation đầu tiên**.

Một `app_opened` phát trong `onResume` có thể xuất hiện hàng chục lần do permission dialog, rotation hoặc background/foreground; nếu tính như first open sẽ phóng đại acquisition.

### 2.5. Sign-up và sign-in không nhất thiết là activation

Đăng nhập có thể là bước cần cho workflow nhưng chưa tạo giá trị nghiệp vụ. Trong FieldOps:

- `sign_in_succeeded`: authentication thành công.
- `onboarding_completed`: hướng dẫn đã xong.
- `first_job_saved_local`: biên bản đủ điều kiện đã commit bền.
- `activation_qualified`: canonical milestone đầu tiên từ save local.
- `first_job_synced_confirmed`: backend ACK đúng owner/operation.

Không dùng `sign_in_succeeded` thay activation chỉ vì nó dễ đo và có tỷ lệ cao.

### 2.6. Định nghĩa activation phải gắn giá trị sản phẩm

“Mở trang chính 3 giây” không đại diện giá trị FieldOps. “Tạo một biên bản hợp lệ, lưu được khi offline, còn sau process death” phản ánh nhu cầu chính. Một sản phẩm khác như app giao đồ ăn có thể chọn đơn hàng thành công, app luyện tập chọn buổi học hoàn tất, app đọc tài liệu chọn lưu/nội dung đã đọc có ý nghĩa. **Tên `activation` giống nhau không cho phép so tỷ lệ xuyên sản phẩm khi định nghĩa khác**.

### 2.7. Activation local và confirmed sync là hai trục

Một kỹ thuật viên có thể hoàn tất biên bản ngoài vùng phủ sóng. **Local activation** được tính khi transaction thành công và QA chứng minh dữ liệu tồn tại. **Server confirmation** chỉ được tính khi backend xác nhận. Nếu đội muốn đo “activation đã có giá trị với tổ chức” theo server, tạo metric **server-confirmed activation conversion** riêng, với window riêng và cohort attribution có ghi rõ, không đổi định nghĩa giữa tháng.

### 2.8. Chỉ số nên có tên tự mô tả

| Metric | Mẫu số | Tử số | Không được gọi |
| --- | --- | --- | --- |
| `first_open_observed_instances` | Eligible app instances | Mỗi instance có first-open event canonical | Store installs |
| `activation_local_72h_rate` | First-open eligible instances đã mature | Những instance có first local qualified ≤72h | Sync success |
| `activation_sync_confirmed_72h_rate` | Cùng cohort nếu thiết kế như vậy | Những instance có server confirmation ≤72h | Local activation |
| `sign_in_after_first_open_rate` | First-open eligible instances | Sign-in success trong window định nghĩa | New signed-up humans |
| `onboarding_completion_rate` | Người/instances bắt đầu onboarding theo spec | Hoàn thành onboarding | Product activation |
| `store_download_count` | Định nghĩa của Apple/Google | Store-report count | SDK first-open users |

## 3. Hợp đồng sự kiện (event contract) cho app Android/iOS

### 3.1. Từ điển trước khi gắn SDK

Mỗi event nên có:

1. **`event_name`** ổn định, dạng `snake_case`.
2. **`schema_version`** và **`definition_version`** nếu ý nghĩa hành vi thay đổi.
3. **Trigger** chính xác: gọi ở đâu, sau điều kiện nào.
4. **Unit**: event, app instance, authenticated account hay transaction.
5. **Properties** cho platform/build/environment/channel khi hợp lệ.
6. **Timestamp** event happened và ingest happened.
7. **ID/idempotency** và quy tắc duplicate.
8. **Privacy/consent/access**: thu hay không thu trong trạng thái nào.
9. **Validation** trên client/backend và unknown fields.
10. **Owner**, test oracle, retention, deprecation/migration.

### 3.2. Bộ tên sự kiện chuẩn được đề xuất

| Sự kiện | Trigger và ý nghĩa | Số lần kỳ vọng |
| --- | --- | --- |
| `first_open_observed` | First eligible interactive open của app instance | Tối đa 1 lần canonical/instance |
| `analytics_first_observed_open` | Lần đầu được quan sát **sau khi collection được phép**, nếu không phải true first-open | Tối đa 1/instance |
| `session_started` | Mốc session theo timeout/lifecycle đã định | Nhiều/instance |
| `onboarding_started` | Vào flow onboarding có ý nghĩa | Có thể nhiều |
| `onboarding_completed` | Tất cả bước bắt buộc kết thúc | Theo flow/version |
| `sign_in_succeeded` | Server auth thành công | Nhiều/instance |
| `first_job_saved_local` | First valid record committed trong durable storage | Một milestone |
| `activation_qualified` | Event canonical khi business predicate local đạt lần đầu | Tối đa 1/instance/definition |
| `first_job_synced_confirmed` | Backend ACK cho đúng first valid record/operation | Một milestone |
| `app_version_changed` | Phát hiện app build thay đổi kể từ lần quan sát trước | Nhiều qua thời gian |
| `analytics_consent_changed` | Thay đổi quyền collection theo policy | Chỉ thu/ghi trong phạm vi được phép |

Hai tên first-open **không được cộng thành hai cohort first opens**: chọn rõ đối tượng metric và chỉ dùng event thích hợp. Trong case đo `activation_local_72h_rate`, mẫu số chỉ bao gồm `first_open_observed` của eligible instances; những người chỉ có `analytics_first_observed_open` vào ngày khác thuộc **cohort khác hoặc excluded**, không âm thầm backfill.

### 3.3. Schema JSON minh họa

~~~json
{
  "event_id": "evt-fo-android-0001",
  "event_name": "first_open_observed",
  "schema_version": 1,
  "definition_version": "first-open-v1",
  "occurred_at_utc": "2026-12-02T08:00:00Z",
  "app_instance_id": "instance-random-android-a1",
  "session_id": "sess-random-a1-01",
  "platform": "android",
  "app_id": "com.example.fieldops",
  "app_version": "4.2.0",
  "app_build": "420100",
  "environment": "production",
  "distribution_source": "google_play",
  "acquisition_channel": "paid",
  "attribution_status": "provider_observed",
  "campaign_key": "campaign-approved-code",
  "is_test_event": false
}
~~~

**Các trường dữ liệu chỉ là schema minh họa**. `event_id` phải được tạo ngẫu nhiên/ổn định cho logical event và lưu trước retry; ví dụ tuần tự ở trên chỉ để dễ đọc, **không** dùng sequence đoán được làm public identity. `campaign_key` nên là code/allowlisted key, **không** raw click URL chứa email, referrer token hay PII.

### 3.4. Phân biệt schema và metric definition

`schema_version=1` quyết định kiểu/trường của payload. `definition_version=activation-local-v1` định nghĩa **thế nào là kích hoạt**. Khi chuyển từ “lưu biên bản” sang “đồng bộ hoàn tất”, không chỉ đổi SQL rồi vẫn gọi metric cũ. Tạo `activation-server-v1` và công bố sự thay đổi; nếu cần backfill phải có nguồn lịch sử đủ/được phép, còn không thì tách series.

### 3.5. Event identity khác business identity

`event_id` chống gửi trùng telemetry. `operation_id` định danh **business upload/sync** để backend idempotent. `app_instance_id` định danh scope phân tích local. `session_id` chia phiên. **Không dùng một trường cho tất cả**, vì hành vi, TTL, quyền/retention và rủi ro privacy khác nhau.

### 3.6. Các properties cần được giới hạn

| Property | Đề xuất | Không nên |
| --- | --- | --- |
| Platform | `android/ios` | Tùy ý viết “iPhone”, “iOS APP” |
| Build | Android integer/string, iOS CFBundleVersion string | Trộn versionName và build trong một trường |
| Channel | `paid/organic/unknown` theo evidence | Gán unknown thành organic |
| Campaign | ID từ allowlist/trusted provider | Raw URL với token/PII |
| OS | API level / major OS theo privacy policy | Full device fingerprint |
| App ID | Bundle/application ID theo release registry | Display name do user nhập |
| Environment | `production/staging/internal_test` | Debug events thành production |
| Job type | Enum `inspection/audit` | Nội dung biên bản khách |
| Pending count | Bucket `0/1-5/6+` nếu cần | Danh sách file ảnh/đường dẫn nội bộ |

### 3.7. Sự kiện quan trọng nhưng không nên luôn gửi

Một app có thể lưu state kỹ thuật local để đảm bảo hoạt động (ví dụ `analytics_observation_state` hoặc transaction pending), nhưng **không có nghĩa được phép gửi dữ liệu đó ra ngoài**. Trước khi thiết kế SDK, làm rõ consent/legal basis/data policy; khi không được phép, analytics pipeline phải **ngừng collection và không backfill bí mật**, còn chức năng app vẫn chạy.

### 3.8. Định nghĩa phiên bản lúc xảy ra

Một first open ở Android 4.2.0 và activation ở Android 4.2.1 phải giữ:

- `first_open_build=420100` cho cohort acquisition.
- `activation_build=420101` cho diagnostics/quality of activation.
- `ingested_at` trên server là thời gian nhận, **không ghi đè build của event**.

Báo cáo version-based cohort phải nói rõ đang dùng **first-open build** hay **activation build**. Không dùng `max(app_build)` của user để gán mọi event cũ về bản mới.

## 4. Thiết kế định danh và quyền riêng tư xuyên Android/iOS

### 4.1. App instance là đơn vị kỹ thuật, không là con người

Một người có thể có Android và iPhone; cài lại một app có thể reset app instance; nhiều người dùng một máy có thể dùng chung install. Do đó nếu cộng `1.200 + 800 = 2.000`, ta nói **2.000 app instances quan sát**, **không** nói 2.000 người mới duy nhất.

Để đo unique authenticated humans phải có **mô hình định danh hợp pháp**, consent/permission, cross-device linking policy và handling user merges; không tự nối bằng phone/email/device fingerprint.

### 4.2. Vòng đời app_instance_id

Khuyến nghị cho metric cài đặt quan sát theo app sandbox:

1. Tạo UUID ngẫu nhiên **khi thật sự có thể lưu state** theo quyền/policy.
2. Lưu vào app-private persistent storage thích hợp, không phát tán.
3. Giữ qua app update và process restart.
4. Làm rõ **reinstall, backup/restore, device transfer** sẽ reset hay khôi phục theo semantics được chọn.
5. Nếu muốn reinstall là instance mới, thiết kế storage/backup exclusions phù hợp và kiểm device tests; không giả iOS Keychain hay Android backup luôn bị xóa giống nhau.
6. Khi user rút consent, xử lý events/ID/retention theo policy, không dùng ID cũ để lén nối lại.

**Lưu ý:** platform có thể khôi phục app data khác nhau, kể cả Keychain/backup; một UUID local **không phải bằng chứng pháp lý/chắc chắn về fresh install**.

### 4.3. Guest, login và account switch

Khi A logout/B login trên cùng instance:

- App-instance conversion có thể đã được tính một lần trước đó.
- Account-based activation nếu sản phẩm cần phải có **metric khác** với policy rõ.
- Không gán event activation của A cho B vì callback đến muộn.
- Không gửi stable account ID/tenant vào third-party analytics nếu không có mục đích/quyền và bảo vệ phù hợp.
- Backend object/tenant authz **độc lập** analytics metadata.

### 4.4. Anonymous analytics không đồng nghĩa vô danh tuyệt đối

Một ID ngẫu nhiên bền vẫn có thể là dữ liệu cho phép nhận diện hoặc liên kết theo quy định và context. Hash email cũng có thể bị nối/đoán. Cần data minimization, consent/lawful basis, retention, access controls, deletion và provider disclosures; **không** gọi event “anonymous” để bỏ qua review privacy.

### 4.5. ATT, IDFA và privacy trên iOS

Khi sử dụng IDFA hoặc tracking thuộc phạm vi App Tracking Transparency (ATT), phải tuân quy trình xin phép và các chính sách Apple hiện hành. **Không được fingerprinting, ghép các tín hiệu thiết bị hay chuyển sang định danh bí mật để lách việc người dùng không đồng ý tracking.** App có thể triển khai **đo lường tổng hợp/attribution APIs** mà Apple cho phép với dữ liệu phù hợp chính sách; đó không đồng nghĩa truy xuất user-level campaign cho mọi lần cài.

### 4.6. Android ad identifier, permission và attribution

Android có các quyền/quy định về advertising ID, Play Install Referrer và những API liên quan tùy phiên bản/kênh/chính sách. Một advertising ID không được coi là key bắt buộc của `first_open_observed`. Khi thiếu quyền/consent/nguồn, channel **unknown/unattributed**; không tự tạo device fingerprint từ IMEI/MAC/OS build/location để bù.

### 4.7. Analytics opt-out không làm app mất chức năng

Luồng cài → mở → hoàn tất biên bản phải chạy kể cả khi user không đồng ý optional analytics. Đừng đặt điều kiện `track(activation)` thành bước bắt buộc để transaction commit hoặc hiển thị màn thành công. Tách analytics outbox khỏi business outbox, bảo đảm lỗi SDK không gây mất việc làm của người dùng.

### 4.8. Chính sách xóa và dữ liệu còn pending

Khi rút consent, system phải xử lý **ngừng collection, purge/retention/đáp ứng yêu cầu xóa** theo policy; không tùy tiện xóa ảnh gốc/biên bản chưa đồng bộ vì nhầm analytics outbox với business storage. Analytics không là nguồn lưu file user-owned; số liệu cohort có thể thay đổi do deletion/retention và phải công bố cách đo.

## 5. Kênh phân phối khác kênh thu hút người dùng

### 5.1. Hai câu hỏi, hai thuộc tính

**Distribution source** trả lời “Ứng dụng được phân phối qua đường nào?”: Google Play, App Store, TestFlight, enterprise/internal, một store Android khác, preinstalled, side-load hợp lệ hoặc `unknown`.

**Acquisition channel** trả lời “Yếu tố thu hút nào được attribution system cho phép gán cho lượt tương tác/cài?”: paid, organic, referral, owned, unknown. Một app tải từ **Google Play** vẫn có thể đến từ ad campaign, tìm kiếm tự nhiên, email hoặc một deep link. Do đó không gán `distribution_source=google_play` bằng `acquisition_channel=organic`.

### 5.2. Taxonomy kênh chuẩn cho case

| Trường | Giá trị chuẩn | Quy tắc |
| --- | --- | --- |
| `distribution_source` | `google_play/app_store/testflight/enterprise/other_store/unknown` | Source cài đặt đã xác minh khi có thể |
| `acquisition_channel` | `paid/organic/referral/owned/unknown` | Chỉ theo evidence attribution đủ quyền |
| `attribution_status` | `provider_observed/aggregate_only/self_reported/unattributed/unavailable` | Độ tin cậy/độ chi tiết |
| `attribution_provider` | `play_referrer/allowed_mobile_attribution/apple_aggregate/none` | Tên nguồn theo allowlist |
| `campaign_key` | Code đã mapping/trusted | Không là raw click URL |
| `attribution_model` | `last_eligible_touch/aggregate_only/unknown` | Không suy nếu provider không nói |
| `lookback_window` | Tùy provider và policy đã ghi | Không tự mặc định 30 ngày |
| `channel_definition_version` | `channel-v1` | Đổi mapping phải version |

Đừng gộp `paid` và `google_play` vào cùng cột `source`. Một trường trả lời **marketing attribution**, trường kia trả lời **store/runtime distribution**.

### 5.3. Organic không phải phần còn lại bằng cách trừ

Nếu 300 app instances có paid attribution và 900 không có campaign evidence, không được khẳng định 900 là organic. Trong 900 có thể có referral, direct visit, provider không hỗ trợ, consent từ chối, attribution window hết hoặc dữ liệu đến muộn. Chỉ gọi organic nếu **quy trình phân loại đã được xác nhận** cho nguồn cụ thể; còn lại là `unknown/unattributed`.

### 5.4. Bảng theo kênh của FieldOps (synthetic)

| Platform | Channel | First-open instances | Activation ≤72h | Conversion |
| --- | --- | ---: | ---: | ---: |
| Android | Paid | 300 | 90 | **30,00%** |
| Android | Organic | 700 | 280 | **40,00%** |
| Android | Unknown/unattributed | 200 | 40 | **20,00%** |
| **Android tổng** | | **1.200** | **410** | **34,17%** |
| iOS | Paid | 200 | 50 | **25,00%** |
| iOS | Organic | 300 | 120 | **40,00%** |
| iOS | Unknown/unattributed | 300 | 60 | **20,00%** |
| **iOS tổng** | | **800** | **230** | **28,75%** |
| **Hai nền tảng** | | **2.000 app instances** | **640** | **32,00%** |

Hàng `organic` ở bảng **được định nghĩa như một cohort có attribution có thể kiểm trong fixture giả**, không có nghĩa hệ thống thực luôn nhận diện được organic. Không kết luận “paid thấp vì chất lượng ads kém”: có thể người dùng paid mới, campaign/OS mix, cửa sổ quan sát hoặc consent khác.

### 5.5. Attribution bất đồng với deep link

Một người thấy quảng cáo, cài app rồi mở bằng deep link từ email có:

- `acquisition_channel=paid` theo một mô hình/provider hợp lệ.
- `entry_surface=email_deep_link` ở session.

Đây là hai câu hỏi khác. **Không ghi đè kênh acquisition tại first open bằng mọi deep link mới nhất**. Ghi entry source riêng cho navigation analysis, không coi raw deep-link URL là campaign metadata được tin.

### 5.6. Attribution theo thời điểm và model

Attribution window có thể dùng **click-time**, **install-time**, **first-open-time** hoặc **conversion-time** theo provider. Metric product activation vẫn cần anchor **first-open_at** và window **72 giờ** theo contract của case. Nếu paid attribution đến trễ, channel có thể được bổ sung theo quy trình có version/audit; **không** để report lịch sử âm thầm đổi số mà không có as-of date và restatement policy.

### 5.7. Attribution có thể ở mức tổng hợp

Một báo cáo aggregate của Apple có thể trả số chuyển đổi theo campaign/source phù hợp **không kèm app-instance ID**. Không được giả có thể join mỗi aggregate row với `app_instance_id` để gán channel. Có thể lập **hai báo cáo riêng**: attribution tổng hợp theo provider và activation cohorts từ app telemetry, ghi rõ không thể tính per-channel activation nếu thiếu liên kết hợp lệ.

### 5.8. Một chiến dịch không đồng nghĩa một version

Chiến dịch paid có thể kéo dài trong lúc Android 4.2.0→4.2.1 và iOS 4.2.0→4.2.1 rollout. Nếu activation cải thiện, kiểm **first-open build**, campaign allocation và user mix; đừng ghi toàn bộ hiệu quả lên “campaign mới” hoặc “app mới” khi cả hai đổi cùng lúc.

## 6. Android: quan sát first open và install attribution đúng phạm vi

### 6.1. Lấy app/build từ bản đang chạy

Trong Android, bản phân phối có `applicationId`, `versionName` và `versionCode`; `namespace` của mã nguồn không thay thế identity app. Kotlin/Java package của lớp Activity có thể khác `applicationId`. Ví dụ **minh họa**:

~~~kotlin
data class AndroidReleaseIdentity(
    val packageName: String,
    val versionName: String,
    val versionCode: Long
)

fun readReleaseIdentity(context: android.content.Context): AndroidReleaseIdentity {
    val info = context.packageManager.getPackageInfo(context.packageName, 0)
    val code = androidx.core.content.pm.PackageInfoCompat.getLongVersionCode(info)
    return AndroidReleaseIdentity(
        packageName = context.packageName,
        versionName = info.versionName ?: "unknown",
        versionCode = code
    )
}
~~~

Phụ thuộc `androidx.core` nếu dùng `PackageInfoCompat`, và cần kiểm behavior/SDK version thực. **Không dùng BuildConfig.DEBUG để suy app đã tải từ Play**, vì debug flag khác distribution channel.

### 6.2. Đừng phát first open từ mọi Activity.onCreate

Activity có thể được tái tạo khi rotation, process death, multi-window hoặc navigation. `Application.onCreate` cũng có thể chạy trong một số process/entry path trước trải nghiệm UI. Đặt trigger ở **điểm first interactive experience** được xác nhận, rồi gọi một **idempotent analytics coordinator** chỉ tạo event nếu chưa có canonical marker trong durable local transaction.

Đừng tin flag tạm trong singleton; process restart sẽ reset và nhân đôi lượt first open.

### 6.3. Mô hình Android Room transaction

~~~kotlin
enum class OpenObservation {
    FIRST_OPEN_RECORDED,
    ANALYTICS_ENROLLMENT_RECORDED,
    ALREADY_OBSERVED,
    NO_OPTIONAL_EVENT
}

interface FirstOpenStore {
    /**
     * Implement with one atomic local Room transaction:
     * 1. Get/create ONE stable random app_instance_id.
     * 2. Read and persist the first-interactive marker.
     * 3. If this is first interactive open AND collection is allowed,
     *    enqueue one "first_open_observed" event.
     * 4. If interactive open happened earlier without permission,
     *    enqueue "analytics_first_observed_open" only on first
     *    permitted later observation, never a retroactive first open.
     * 5. If collection is disallowed, emit no optional event.
     * 6. Commit marker and any event_outbox insert together.
     * Generate one opaque event_id per logical milestone; reuse on retry.
     */
    suspend fun recordInteractiveOpen(
        collectionAllowed: Boolean,
        observedAtEpochMillis: Long
    ): OpenObservation
}

suspend fun onInteractiveExperienceReady(
    collectionAllowedNow: Boolean,
    store: FirstOpenStore,
    clockMillis: () -> Long
): OpenObservation {
    return store.recordInteractiveOpen(
        collectionAllowed = collectionAllowedNow,
        observedAtEpochMillis = clockMillis()
    )
}
~~~

Đây là **hợp đồng thuật toán**, không phải implementation Room hoàn chỉnh. Repository phải có unique constraints và transaction để duy trì `app_instance_id` ổn định, đánh dấu lần interactive thực đầu tiên ngay khi được policy cho phép, ghi event outbox nguyên tử và chống race. Nếu lần interactive đầu **không được phép gửi analytics**, lần cấp quyền sau chỉ tạo `analytics_first_observed_open`, không biến thành một sự kiện first-open hồi tố. Không xóa/sửa dữ liệu nghiệp vụ nếu analytics không ghi được.

### 6.4. Một repository contract khả dụng hơn

~~~text
table app_instance
  primary key: local singleton
  instance_id: random opaque UUID
  first_interactive_at: optional local operational timestamp
  analytics_first_open_recorded: boolean
  consent_state: allowed/denied/unknown, policy-scoped

table analytics_outbox
  event_id: unique
  instance_id
  event_name
  occurred_at_utc
  payload_version
  allowed_to_send
  send_state: PENDING/SENDING/ACKED

transaction:
  check allowed collection and first eligible open
  create or retrieve stable instance ID
  insert one first-open event + mark recorded atomically
  commit
~~~

Khi analytics collection **không được phép**, một local operational marker có thể vẫn cần để không nhầm trải nghiệm UX, nhưng scope, retention và việc có được lưu hay không phải theo policy. Không gửi raw first-open về server khi `allowed_to_send=false`.

### 6.5. Play Install Referrer không thay store install event

Google Play có **Install Referrer API** cho tình huống phù hợp khi app được cài từ Play và SDK/version/policy cho phép. Referrer metadata có thể chứa thông tin referral/click/install theo API, **không** phải bằng chứng attribution cho mọi Android installs hay đảm bảo một người đã mở app. Cần:

1. Xác nhận **distribution source thực** có hỗ trợ referrer.
2. Query/referrer theo lifecycle và giới hạn API.
3. Validate dữ liệu, campaign allowlist, trusted mapping.
4. Không tự suy paid chỉ vì có UTM text bất kỳ.
5. Không log raw URL/PII và không fingerprint khi thiếu referrer.
6. Ghi status `unavailable/unknown` khi không có nguồn đáng tin.

Lấy `installReferrer` do client nhận **không tự chứng minh click quảng cáo là hợp lệ**; chống gian lận/verification tùy provider, không đưa thông số marketing chưa được kiểm vào financial reporting.

### 6.6. Những đường cài Android không có Play referrer

Internal APK, enterprise management, third-party stores, preinstall, restore/backup, side-load hợp lệ hoặc Google Play unavailable có cơ chế khác. Không cố tự tạo một `play_install_referrer` giả; ghi `distribution_source=unknown/other_store` theo bằng chứng, và đưa các instances vào cohort thích hợp nếu được phép.

### 6.7. Android app update không phải first open mới

App 4.2.0→4.2.1 phải:

- Giữ `app_instance_id` trong semantics đã chọn.
- Có thể phát `app_version_changed` khi thấy build đổi.
- Không phát lại `first_open_observed` vì update.
- Không reset `activation_qualified` chỉ vì versionCode tăng.
- Giữ `first_open_build` trong cohort cũ.

Nếu Android backup/restore khôi phục flags và local ID, QA phải xác minh cách xử lý theo policy app; không khẳng định restored app là fresh install chỉ vì package manager trả thời điểm nào đó.

### 6.8. WorkManager và gửi sự kiện lúc offline

Analytics gửi bất đồng bộ khi có mạng theo **backoff/constraints**. WorkManager có thể trì hoãn, retry hoặc chạy lại sau process death; không bảo đảm sự kiện đến server đúng thời điểm client phát. **Event occurred time phải cố định** khi milestone xảy ra, còn `received_at` ghi từ server. Nếu delivery làm app UI bị chặn hoặc xóa business files khi lỗi, thiết kế sai.

## 7. iOS: first launch, App Store download và privacy-aware attribution

### 7.1. Lấy marketing/build version

~~~swift
import Foundation

struct IOSReleaseIdentity: Sendable {
    let bundleId: String
    let marketingVersion: String
    let buildNumber: String
}

func readIOSReleaseIdentity() -> IOSReleaseIdentity {
    let b = Bundle.main
    return IOSReleaseIdentity(
        bundleId: b.bundleIdentifier ?? "unknown",
        marketingVersion:
            b.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String
            ?? "unknown",
        buildNumber:
            b.object(forInfoDictionaryKey: "CFBundleVersion") as? String
            ?? "unknown"
    )
}
~~~

Đây là runtime metadata minh họa; iOS `CFBundleVersion` **không phải Android versionCode** dù cùng lưu trong trường canonical `app_build` ở dạng string. Luôn giữ `platform`, `bundle_id` và semantics riêng. App Store build được chọn/distributed phải đối chiếu với actual App Store Connect record khi phân tích release performance.

### 7.2. SwiftUI scenePhase không phải callback first install

`scenePhase` có thể chuyển active/inactive/background nhiều lần, multi-window hoặc sau hệ điều hành kết thúc tiến trình. UIKit app/scene delegates cũng có nhiều lifecycle callbacks. Không gọi `first_open_observed` trên mọi `.active`. Trigger tại một coordinator quản **điểm vào trải nghiệm có thể tương tác**, kiểm durable marker và consent.

### 7.3. Local state và tính nguyên tử

`UserDefaults` có thể phục vụ settings đơn giản nhưng **không phải transactional outbox + state update** cho event cần exactly-once logical recording. Sử dụng storage/SQLite/Core Data thích hợp để ghi **marker + event outbox trong cùng transaction**, hoặc thiết kế idempotent state machine kèm recovery. Tránh ghi `firstOpenSent=true` rồi crash trước khi enqueue; sau relaunch không còn event.

### 7.4. Ví dụ Swift orchestration

~~~swift
import Foundation

enum OpenObservation: Sendable {
    case firstOpenRecorded
    case analyticsEnrollmentRecorded
    case alreadyObserved
    case noOptionalEvent
}

protocol MilestoneRepository: Sendable {
    // Implement in one durable transaction:
    // persist first-interactive state and one event in an outbox.
    // If no permission at first interactive open, later consent
    // may generate analytics_first_observed_open, not backfilled first_open.
    // Keep a stable app-instance ID and reuse logical event IDs on retry.
    func recordInteractiveOpen(
        collectionAllowed: Bool,
        observedAt: Date
    ) async throws -> OpenObservation
}

func onInteractiveExperienceReady(
    collectionAllowed: Bool,
    repository: any MilestoneRepository,
    now: Date
) async throws -> OpenObservation {
    try await repository.recordInteractiveOpen(
        collectionAllowed: collectionAllowed,
        observedAt: now
    )
}
~~~

**Đây là interface minh họa**, không phải implementation SwiftData/SQLite đầy đủ hay đoạn đã compile. Repository phải chống concurrent scene activations bằng unique constraint/transaction, duy trì `app_instance_id` và event ID ổn định qua retry, đồng thời **phân biệt lần tương tác đầu với lần quan sát đầu được phép**. Khi collection bị từ chối, business flow vẫn chạy và không có optional telemetry gửi đi.

### 7.5. iOS reinstall, Keychain và backup

Một `UserDefaults` marker có thể có hành vi khác `Keychain` hoặc backup/restore giữa reinstall/device migrations. Không dùng Keychain để âm thầm giữ một tracking ID bền vượt sự kỳ vọng về xóa app/consent. Nếu muốn nhận diện app instance mới theo reinstall, **định nghĩa rõ và kiểm thực tế trên các đường cài/restore**; không dựa một khẳng định tuyệt đối như “uninstall luôn xóa mọi ID”.

### 7.6. Attribution APIs trên iOS không cấp user-level campaign mặc định

Apple cung cấp các cơ chế attribution và đo quảng cáo theo chính sách như **SKAdNetwork** và những giải pháp **AdAttributionKit** theo OS/version/điều kiện áp dụng, thường hỗ trợ aggregate/privacy-preserving measurement. Các APIs có thể có delay, threshold, giới hạn postback và không cung cấp joinable per-install attribution cho mọi lần cài. ATT áp dụng khi tracking thuộc phạm vi yêu cầu; **không dùng fingerprinting hoặc IDFA khi không được phép** để lấp missing attribution.

Nếu cần so paid campaign iOS với activation user-level, phải có **phương pháp attribution được hỗ trợ, quyền cho phép, và mẫu số tương thích**. Nếu chỉ có aggregate install postbacks, báo hiệu quả ở **aggregate level**; không tạo giả trường campaign cho từng `app_instance_id`.

### 7.7. Deep link, campaign và consent

Universal Links có thể mang context để định tuyến người dùng, nhưng:

- Không tự gán **paid acquisition** từ một link có query param.
- Không log raw URL chứa token/redeem code/PII.
- Không bypass ATT và SDK collection permission.
- Có thể ghi `entry_surface` allowlisted cho các phiên được phép.
- Khi deferred deep link không được cung cấp, dùng `unknown` thay vì đoán.

### 7.8. TestFlight không phải production acquisition

TestFlight installs/opens là hành vi thử nghiệm; phải gắn `environment=testflight` hoặc distribution tag phù hợp và **lọc khỏi production growth funnel**. External TestFlight review không làm những testers trở thành người dùng acquisition production. Một tester có app debug, TestFlight và App Store trên cùng thiết bị có thể dùng các build/identity/analytics configs khác; cần QA phân tách.

## 8. Hai phiên bản cùng một app instance: tránh phá cohort

### 8.1. Cần hai cột version

Một user trên Android:

~~~text
2026-12-02 08:00 UTC  first_open_observed on 4.2.0 (420100)
2026-12-03 07:00 UTC  app_version_changed to 4.2.1 (420101)
2026-12-03 10:00 UTC  activation_qualified on 4.2.1 (420101)
2026-12-03 11:00 UTC  event received by analytics server
~~~

Định nghĩa cửa sổ: từ 02/12 08:00 đến trước/sát 05/12 08:00 theo quy tắc biên của bài. Activation sau **26 giờ**, nên thuộc **cohort first-open build 420100** và có **activation build 420101** để chẩn đoán. Không chuyển cohort sang 420101 chỉ vì hoạt động cuối xảy ra sau update.

### 8.2. Bảng phân loại theo first-open build

| Platform | First-open build | Instances | Activated ≤72h | Conversion |
| --- | --- | ---: | ---: | ---: |
| Android | 4.2.0 (420100) | 800 | 240 | **30,00%** |
| Android | 4.2.1 (420101) | 400 | 170 | **42,50%** |
| **Android tổng** | | **1.200** | **410** | **34,17%** |
| iOS | 4.2.0 (120) | 500 | 115 | **23,00%** |
| iOS | 4.2.1 (121) | 300 | 115 | **38,33%** |
| **iOS tổng** | | **800** | **230** | **28,75%** |

Đây là **bảng khác phép phân loại theo channel tại mục 5** nhưng trên cùng cohort tổng. Không có bảng giao `build × channel`, nên không thể suy “Android paid build 420101 đã có N activations” chỉ từ hai bảng marginal.

### 8.3. Version của event khác version của attribution

Attribution đôi khi chỉ biết thời điểm mở/cài, còn activation xảy ra sau update. Giữ:

~~~text
first_open_app_version/name/build
activation_app_version/name/build
attribution_observed_at, attribution_model_version
analytics_event_schema_version
activation_definition_version
server_ingested_at
~~~

Với một report theo acquisition channel, chọn **channel as-of first-open** hoặc một freeze rule có restatement policy. Không vô hạn ghi đè từ session source mới nhất lên source của cohort cũ.

### 8.4. Release effect khác causal effect

Build 4.2.1 có conversion cao hơn 4.2.0 ở fixture nhưng có thể vì:

- Cohort có marketing/channel composition khác.
- Users dùng OS/model khác.
- Người dùng nhận build 4.2.1 vào ngày khác, thời gian observation khác.
- Feature flags/backend readiness thay đổi.
- 4.2.0 users có thể update trước activation.
- Consent coverage khác nhau.

Muốn kết luận **bản 4.2.1 gây tăng activation**, cần thiết kế so sánh/experiment phù hợp và kiểm nhiễu, không chỉ lấy hai tỷ lệ thô.

### 8.5. Không gộp Android build code và iOS build number bằng numeric sort

Android `420101` và iOS `121` là hệ version độc lập. Nếu lưu cả hai trong `app_build` dạng string, group theo `platform + app_id + app_build`. Không dùng `MAX(app_build)` để nói đâu là “bản mới nhất chung” giữa nền tảng. Marketing version cũng có thể đổi khác lịch release giữa Android/iOS.

### 8.6. Multi-platform app cần versioned canonical taxonomy

Kotlin/Swift có thể khác implementation nhưng analytics canonical event phải có cùng **business predicate và test oracle**. Ví dụ “first_job_saved_local”:

- Android: Room transaction commit success.
- iOS: Core Data/SwiftData/SQLite durable save success.
- Cả hai: validate required fields, owner, ID và local persistence; offline vẫn tính.
- Cả hai: backend confirmation là một event riêng.

Nếu Android tính khi bấm nút Save còn iOS tính sau commit, tỷ lệ Android có thể cao hơn do **instrumentation bias**, không phản ánh trải nghiệm tốt hơn.

### 8.7. Quy tắc version của report

Mỗi dashboard tile cần:

- `metric_definition_version`.
- `event_schema_version(s)` hỗ trợ.
- `cohort_platform/build/channel_mapping_version`.
- `observation_window + watermark`.
- `date_as_of`.

Một phép đo đã xuất vào báo cáo tháng không được đổi nghĩa âm thầm sau deploy SDK; khi reprocess, giữ revision/audit và giải thích chênh lệch.

## 9. Consent đến muộn, cài lại và các trạng thái “không quan sát”

### 9.1. Ba tình huống phải tách

Trong ví dụ **sản phẩm chỉ gửi optional analytics khi collection được phép**:

| Tình huống | Hành vi đúng | Đối tượng metric |
| --- | --- | --- |
| Được phép từ first interactive open | Ghi `first_open_observed` một lần | Cohort first-open theo bài |
| Chưa được phép lúc first open, cho phép hai ngày sau | Không tự tạo bản ghi first-open ngày cũ; lần observation đầu là `analytics_first_observed_open` | Cohort analytics enrollment khác |
| Không được phép trong toàn bộ thời gian | Không gửi optional telemetry | Không nằm trong observed cohort; coverage unknown |

Không có một luật pháp “phải xin opt-in cho mọi sự kiện ở mọi quốc gia” do bài khẳng định. Đây là **product policy minh họa**; ứng dụng thật xác định lawful basis, consent và ATT/tracking obligations theo pháp lý/Apple/Google SDK policies phù hợp.

### 9.2. Vì sao không backfill ngầm?

Nếu event xảy ra ngày 01/12 lúc user từ chối, đến 03/12 mới đồng ý, việc tự động gửi `occurred_at=01/12` có thể vượt scope consent khi người dùng không đồng ý thu thập trước đó. Mặt khác, nếu ghi `first_open_observed` với `occurred_at=03/12`, bạn đã đổi định nghĩa “lần mở đầu tiên”. Cách xử lý thận trọng là **tách milestone được quan sát sau enrollment**, kèm source/eligibility và không coi mọi người được đo như mọi người đã tải app.

### 9.3. State machine local

~~~mermaid
flowchart TD
    OPEN["First interactive experience"] --> C{"Collection permitted then?"}
    C -->|Yes| FO["Create one first_open_observed event"]
    C -->|No| NONE["No optional analytics emitted"]
    NONE --> LATER{"Consent becomes allowed later?"}
    LATER -->|Yes| ENROL["analytics_first_observed_open at new observation"]
    LATER -->|No| EXIT["Remain unobserved"]
    FO --> SAVE["First valid durable record saved"]
    ENROL --> SAVE
    SAVE --> A{"Collection allowed for event?"}
    A -->|Yes| QUAL["Record activation_qualified once"]
    A -->|No| NOQUAL["Do not emit analytics; business save still succeeds"]
~~~

Khi policy thay đổi về việc có được lưu local state trước consent hay không, cần update thiết kế và docs. Sơ đồ không cấp phép thu thập dữ liệu chỉ vì local database có thể lưu; chức năng vẫn phải hoạt động nếu người dùng không chọn analytics.

### 9.4. Đo coverage thay vì giả mọi người được quan sát

Một team có thể ghi **số người được mời/first-time downloads theo store** và **số observed first opens theo SDK** trong hai tiles độc lập. Không lấy hiệu của hai nguồn làm “người không consent”, vì có người chưa mở, cài lại, nhiều thiết bị, store population/period và ingestion khác. **Consent coverage** chỉ có thể tính từ các dữ kiện có quyền và định nghĩa rõ, không cố gắng xác định một cá nhân opt-out bằng fingerprint.

### 9.5. Reinstall và backup phải được thử cụ thể

Thiết kế test Android/iOS cho:

1. Fresh install, first interactive open.
2. App update khi không gỡ app.
3. Force stop/process kill/relaunch.
4. Uninstall/reinstall.
5. Backup/restore/device transfer theo đường được phép.
6. User logout/login account khác.
7. Reset app data (Android) hoặc data migration (iOS) theo policy.

Định nghĩa rõ **khi nào tạo app instance mới** thay vì dùng package-manager timestamps hoặc Keychain marker như chân lý về install. Nếu user có hai app instances sau reinstall, conversion theo instance có thể đếm hai lần nhưng không nói hai người mới.

### 9.6. Người dùng đổi máy giữa cửa sổ 72 giờ

Một user mở Android rồi hôm sau tạo biên bản trên iOS. Theo metric **app-instance conversion** đã chọn, Android instance chưa activation còn iOS instance có thể activation nếu first open eligible của nó; không tự chuyển conversion qua nền tảng. Nếu business cần user-level cross-device conversion, phải tạo **metric khác**, có privacy/identity policy, dedup và tránh gán sai hành vi shared accounts.

### 9.7. First-open có thể không tồn tại dù người dùng đã cài

Các trường hợp:

- Crash trước interactive milestone.
- Không được phép thu analytics.
- App chưa mở hoặc bị gỡ trước khi mở.
- Network offline + event bị mất do outbox design sai.
- SDK init thất bại.
- User dùng distribution ngoài phạm vi báo cáo.

Một funnel không thể tự kết luận **lý do** từ event vắng mặt; cần phân biệt absence vì behavior và absence vì measurement, dùng diagnostics/quản trị dữ liệu theo quyền.

### 9.8. Analytics data deletion và report restatement

Nếu user rút consent/yêu cầu xóa, dữ liệu được xử lý theo retention/deletion policy. Historical aggregates có thể bị điều chỉnh; dashboard nên có **report revision/as-of time** và biết event nào bị loại. Không khôi phục tracking ID từ backup để lách opt-out, cũng không xóa business record như một cách “xóa analytics”.

## 10. Event occurred time, backend received time và cửa sổ 72 giờ

### 10.1. Ba mốc thời gian

- `occurred_at_utc`: thời điểm milestone **thực sự xảy ra** theo client hoặc bằng chứng nguồn, đã kiểm sai lệch đồng hồ.
- `received_at_utc`: thời điểm backend **nhận event**; đáng tin về arrival nhưng không phải lúc user thao tác.
- `first_open_at_utc`: cohort anchor đầu tiên theo canonical event.

Nếu user save offline 23:00 nhưng event đến hôm sau 09:00, conversion window theo **event time** nên xét 23:00, không phải 09:00. Nhưng timestamp client có thể sai: cần quy tắc **quarantine/clock-skew** thay vì tin tuyệt đối.

### 10.2. Khoảng 72 giờ định nghĩa nửa mở

Cho first-open tại `2026-12-02T08:00:00Z`, activation hợp lệ khi:

\[
t_{\mathrm{first}}\le t_{\mathrm{activation}}<t_{\mathrm{first}}+72\text{ giờ}.
\]

Một activation ở **05/12/2026 07:59:59Z** thuộc window. Một event đúng **05/12 08:00:00Z** **không** thuộc nếu dùng quy ước biên trên. Đội cũng có thể chọn inclusive upper bound, nhưng phải thống nhất trong contract/SQL/tests và không đổi tùy dashboard.

### 10.3. Cohort UTC nửa mở

“01/12 đến hết 07/12/2026 UTC” là:

~~~text
first_open_at >= 2026-12-01T00:00:00Z
first_open_at <  2026-12-08T00:00:00Z
~~~

Không dùng `BETWEEN Dec 1 AND Dec 7` trên timestamp nếu upper bound vô tình là `2026-12-07 00:00:00`, bỏ mất gần cả ngày 07/12. ISO string lưu timezone; các phân tích theo ngày địa phương phải chuyển timezone có quy tắc và ghi nó vào metric spec.

### 10.4. Một cohort chưa mature chưa có conversion đầy đủ

Người first-open gần cuối 07/12 có thời hạn tới gần cuối **10/12 UTC**, và sự kiện offline có thể đến trễ. Giả định chính sách data pipeline **cho phép trễ 24 giờ** để công bố cohort đã chốt. Vì vậy analysis snapshot nên chờ đến **không sớm hơn 12/12/2026 00:00 UTC** trong ví dụ này.

`watermark` không bảo đảm **mọi** sự kiện sẽ tới; event đến sau deadline phải có chính sách **late corrections/restatement** và dashboard phân biệt preliminary vs finalized.

### 10.5. Không lưu thời gian bằng giờ thiết bị thiếu offset

Không nên gửi `"2026-12-02 08:00:00"` rồi giả đó là UTC khi user ở Việt Nam. Định dạng:

~~~json
{
  "occurred_at_utc": "2026-12-02T01:00:00Z",
  "client_local_timezone": "Asia/Ho_Chi_Minh",
  "client_utc_offset_minutes_at_event": 420,
  "received_at_utc": "2026-12-02T04:10:00Z",
  "event_time_quality": "client_clock_checked"
}
~~~

Time zone/offset có thể tăng khả năng liên kết dữ liệu cá nhân; chỉ thu nếu cần và được policy cho phép. Ví dụ 08:00 ICT tương ứng 01:00 UTC; `received_at` đến sau 3 giờ 10 phút không có nghĩa event ở 04:10.

### 10.6. Đồng hồ sai và thời gian âm

Nếu client clock chạy chậm 5 ngày, activation có thể bị đặt trước first open hoặc ngoài cohort. Backend cần:

- Kiểm `occurred_at` không xa quá `received_at` theo policy.
- Kiểm thứ tự milestone theo causal constraints.
- Ghi `event_time_quality=suspect`, quarantine/report unknown khi không đủ chứng cứ.
- Không tự sửa event thành giờ server rồi vẫn gọi 72h conversion như cũ.
- Có thể dùng server clock sync/offset estimate khi phù hợp mà không nhận định nó tuyệt đối chính xác.

Không định nghĩa “giữ lại mọi event có timestamp hợp lệ” là đúng khi app clock do người dùng điều chỉnh.

### 10.7. Event đến trước/sau do mạng

Client outbox có thể gửi `activation_qualified` trước `first_open_observed` dù xảy ra sau, do retry/payload scheduling. Backend **không** loại activation ngay chỉ vì chưa thấy first-open tại ingestion time; dùng event-time reconciliation, reorder window và orphan-event metrics. Sau watermark, những orphan vẫn không đủ eligibility thì báo **unlinked/unknown**.

### 10.8. Time of first click không phải time of installation

Marketing attribution có thể ghi click timestamp, ad impression timestamp, store download datetime hoặc first open. **Không dùng click time làm first-open anchor**; nó có thể trước cài nhiều giờ/ngày. Mỗi window có tên và source cụ thể.

## 11. Analytics outbox: at-least-once delivery, exactly-once canonical counting

### 11.1. Chỉ cần một event logic, không hứa mạng exactly once

Trong mạng mobile, client có thể gửi event thành công nhưng response ACK bị mất, hoặc process bị kill giữa commit và gửi. Thiết kế đúng thường là:

- Tạo **một event logical** với `event_id` cố định trong durable storage.
- Gửi **at least once** theo backoff/constraints.
- Backend idempotently ingest, trả ACK cho event ID đã nhận.
- Local queue chỉ đánh dấu delivered sau accepted ACK.
- Warehouse **dedupe** theo event ID + semantic uniqueness.

Không hứa cả transport **exactly once**. Mục tiêu là **canonical count at most once** trên một event/scope có định nghĩa.

### 11.2. Timeline mất ACK

~~~text
10:00:00 local DB commit first valid job
10:00:00 analytics_outbox stores activation_qualified E-1
10:00:02 worker sends E-1
10:00:03 backend stores E-1 and responds ACK
10:00:03 network breaks, client misses ACK
10:05:00 client retries SAME event_id E-1
10:05:01 backend returns idempotent ACK, no new row
10:05:02 client marks E-1 delivered
~~~

Nếu client tạo `E-2` cho mỗi retry, dedup theo event ID không còn bảo vệ. Event ID phải được **tạo trước request và lưu trong transaction** cùng milestone.

### 11.3. SQLite/Room/SwiftData đều cần tính bền

Store tối thiểu:

~~~text
event_outbox(
  event_id TEXT UNIQUE NOT NULL,
  app_instance_id TEXT NOT NULL,
  event_name TEXT NOT NULL,
  definition_version TEXT NOT NULL,
  event_time_utc TEXT NOT NULL,
  payload JSON NOT NULL,
  state TEXT NOT NULL,
  attempt_count INTEGER NOT NULL DEFAULT 0,
  next_retry_at_utc TEXT NULL
)

Unique first_open per app_instance_id and definition version.
Unique activation_qualified per app_instance_id + activation definition.
Business outbox kept separate; its retention is independent.
~~~

Backend cần recheck semantic uniqueness, bởi nếu app bị crash/restore và gửi event IDs khác cho cùng activation, chỉ dedup event ID chưa đủ. Cần quyết định **first canonical event wins** và xử lý conflicting payloads, không âm thầm coi mọi event là hợp lệ.

### 11.4. Không làm chậm giao diện

`Save biên bản` phải commit business data trước. Analytics event có thể được thêm cùng local transaction **nếu không gây phụ thuộc remote analytics**; nếu write analytics thất bại thì **không được làm mất hoặc undo việc lưu dữ liệu nghiệp vụ**. Có thể dùng transaction nghiệp vụ đánh dấu local milestone và sau đó recover event vào analytics outbox được phép; cần kiểm eventual consistency/dedup. Trong mọi trường hợp **không chờ network telemetry trên main thread** để báo save thành công.

### 11.5. Consent revoke và queue

Nếu user rút quyền khi events còn pending:

1. Dừng gửi optional analytics.
2. Áp quy tắc xóa/purge/retention đã phê duyệt.
3. Không gửi queue cũ khi app mở lại chỉ vì `networkAvailable=true`.
4. Không giữ tracking ID qua cài lại để lách opt-out.
5. Business outbox vẫn hoạt động và giữ dữ liệu người dùng.

### 11.6. Retry và privacy-safe telemetry

Để monitor pipeline có thể đo **độ tuổi queue theo bucket**, số lỗi gửi, event DLQ count ở mức tổng hợp theo policy. Không cần log raw payload khi lỗi mạng. SDK exceptions có thể chứa URL/token, cần sanitize trước khi đưa vào crash reports.

### 11.7. Crash/process kill sau local commit

Test điểm rơi:

- Commit biên bản xong nhưng trước enqueue.
- Enqueue xong nhưng chưa send.
- Send xong nhưng chưa ACK.
- ACK đã nhận nhưng client chưa mark delivered.
- App update trong lúc pending.
- User logout hoặc analytics consent thay đổi.

Sau mỗi test, **biên bản và original file bền**; analytics canonical activation nếu được phép **không lặp** khi replay.

### 11.8. Một outbox không có lifetime vô hạn

Thiết kế TTL/retention:

- Optional telemetry có thể hết hạn theo privacy/business policy.
- Quá thời hạn 72h event vẫn có thể được ingest để chẩn đoán nhưng metric finalized cần correction policy.
- Nếu queue quá lớn, sampling/drop rules phải ghi rõ nguồn bias.
- **Không** xóa business uploads trước ACK để “giảm dung lượng analytics”.

Tỷ lệ activation có thể bị thấp khi telemetry outbox bị drop quá sớm; cần data quality alert thay vì giả conversion giảm do UX.

## 12. Backend ingest, semantic dedup và event quality

### 12.1. Tầng raw → canonical → metric

~~~mermaid
flowchart LR
    C["Android / iOS permitted events"] --> O["Durable analytics outbox"]
    O --> I["Authenticated/rate-limited ingest"]
    I --> R["Raw intake + privacy/schema validation"]
    R --> Q{"Valid and permitted?"}
    Q -->|No| QUAR["Quarantine aggregate error / redact"]
    Q -->|Yes| D["Event-ID and semantic dedup"]
    D --> N["Canonical events with event_time + version"]
    N --> F["First-open cohort facts"]
    N --> A["Activation facts"]
    F --> M["Versioned 72h conversion dashboard"]
    A --> M
~~~

Nếu ingest API có quyền riêng với auth backend business API, đừng coi analytics event được client ký/đánh dấu `is_test=false` là proof-of-user. Use server validation/rate limits/anti-abuse and privacy controls suitable for product; client-sent data **không phải authorization**.

### 12.2. Raw event không được trở thành canonical vô điều kiện

Kiểm:

1. `event_name` trong allowlist.
2. `schema_version/definition_version` được hỗ trợ.
3. `app_id/platform/build` tồn tại trong app registry hoặc thuộc env được phép.
4. `event_id/instance_id` có format/size/TTL hợp lý.
5. `occurred_at` parse được và không bất thường.
6. Properties không mang PII/raw URLs/tokens/unknown fields.
7. `channel/source` có mapping/trust level.
8. Test/debug events không nằm trong production.
9. Rate limits và source integrity controls.
10. Semantic uniqueness theo instance + definition.

Không “sửa” các giá trị không hợp lệ bằng cách mặc định `platform=android`, `channel=organic` hoặc `activation=true`.

### 12.3. Dedup sự kiện và business predicate

~~~sql
-- Logical schema, not a migration script for a live database.
CREATE TABLE canonical_events (
  event_id TEXT PRIMARY KEY,
  app_instance_id TEXT NOT NULL,
  event_name TEXT NOT NULL,
  definition_version TEXT NOT NULL,
  occurred_at_utc TIMESTAMP NOT NULL,
  received_at_utc TIMESTAMP NOT NULL,
  platform TEXT NOT NULL,
  app_id TEXT NOT NULL,
  first_event_build TEXT,
  event_build TEXT,
  acquisition_channel TEXT,
  environment TEXT NOT NULL
);

CREATE UNIQUE INDEX first_open_once
ON canonical_events (app_instance_id, definition_version)
WHERE event_name = 'first_open_observed';

CREATE UNIQUE INDEX local_activation_once
ON canonical_events (app_instance_id, definition_version)
WHERE event_name = 'activation_qualified';
~~~

SQL sử dụng **partial unique indexes** phù hợp một số hệ như PostgreSQL/SQLite (đúng phiên bản), **không** phải BigQuery DDL hỗ trợ y nguyên. Dữ liệu thực có thể cần **tenant/app/environment trong uniqueness scope** và deletion/privacy design. Nếu có event trùng `event_id` nhưng payload khác, phải ghi conflict/quarantine; không update canonical event một cách tùy tiện.

### 12.4. Triển khai transactional ingest

~~~text
receive event E
  -> authorize source and validate privacy/schema/size
  -> begin transaction
  -> INSERT event_id E if absent
  -> if existing E with same payload hash: return accepted duplicate
  -> if existing E with different payload hash: return conflict
  -> enforce app_instance + event_name + definition semantic uniqueness
  -> commit
  -> return ACK only after durable commit
~~~

Ứng dụng khi nhận “duplicate already accepted” chỉ mark queue ACKED nếu đó là **cùng event/payload đúng scope**; nếu conflict, phải điều tra. Một backend không nên gửi ACK trước commit rồi làm mất event khi crash.

### 12.5. Attribution enrich là bảng riêng khi cần

Để tránh rewrite canonical first-open:

~~~text
first_open_fact:
  app_instance_id, first_open_at, first_open_build

attribution_fact:
  app_instance_id (only when lawful and joinable)
  channel, source, model_version, observed_at, as_of
  confidence/provenance, precedence

activation_fact:
  app_instance_id, activation_at, activation_build
  definition_version, qualified_durable_save_ref
~~~

Một **aggregate-only Apple attribution report** không có lawful join key thì không vào `attribution_fact` kiểu per instance; giữ một bảng aggregate riêng. Một account attribution update đến sau ngày báo cáo cần versioned restatement, không âm thầm thay channel đã freeze.

### 12.6. Data quality monitors

| Chỉ số chất lượng | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| Duplicate event-ID rate | Retry/idempotency pressure | Tăng do network hay bug |
| Semantic duplicate rate | Một instance nhiều first opens/activations | Có thể lifecycle bug |
| Unknown channel share | Attribution coverage | Không tự đổi unknown→organic |
| Missing build share | Release tagging | Điều tra SDK/config |
| Invalid timestamp share | Clock skew/serialization | Quarantine, không dùng làm window |
| Activation before first open | Ordering/clock/identity | Điều tra causal order |
| Orphan activation count | Out-of-order delivery/missing consent | Chờ watermark, không ép join |
| Consent/exclusion counts | Measurement coverage theo policy | Không fingerprint opt-out |
| Ingest lag p95/p99 | Data freshness | Cohort chưa mature |
| Test events in prod share | Env separation | Gate FAIL nếu vượt policy |
| Dropped outbox event count | Reliability/privacy TTL | Denominator bias |

Các cảnh báo cần thresholds theo baseline thực. Một share `unknown` cao có thể là do iOS privacy-preserving attribution đúng chính sách, **không phải** lỗi phải sửa bằng tracking vượt quyền.

### 12.7. Sửa sự kiện sai mà không phá lịch sử

Nếu app v4.2.0 phát event trùng, có thể dedup trong canonical layer và ghi **metric revision**. Nếu definition bản cũ coi nút Save là success, sau đó sửa thành DB commit, phải tạo definition version mới; không lặng lẽ rewrite lịch sử khiến report tháng trước khác vô lý. Các backfills chỉ dùng dữ liệu có quyền/đủ thông tin và cần audit.

### 12.8. Kiểm toán data lineage

Một con số `640 activated instances` cần truy vết:

~~~text
source environments/builds
event schema and activation definition versions
canonical first-open dedup policy
allowed attribution mappings
cohort window and 72h rule
event-time validity and lateness watermark
privacy exclusions and deletions as-of
SQL/model version and report generated_at
~~~

Nếu thiếu một trường cốt lõi, hãy ghi uncertainty; không tự tạo một số conversion rate đầy vẻ chính xác.

## 13. Công thức chuyển đổi và quy tắc cohort có thể kiểm toán

### 13.1. Công thức chính

Với cohort `C` gồm các app instances có `first_open_observed` canonical, thu thập hợp lệ và đã đủ 72h + lateness allowance:

\[
\mathrm{ActivationRate}_{72h}(C)=
\frac{\left|\{i\in C:\exists a_i,\;
0\le t(a_i)-t(f_i)<72h\}\right|}{|C|}\times100\%.
\]

Trong đó `f_i` là first-open time và `a_i` là **activation_qualified đầu tiên** cùng app instance/definition. Mỗi `i` vào tử **tối đa một lần**, kể cả có 10 save events hoặc gửi retry 10 lần. Nếu `|C|=0`, rate **không xác định/no data**, không ghi 0%.

### 13.2. Tính đúng từ bộ dữ liệu FieldOps

\[
\mathrm{Android}=\frac{410}{1200}\times100\%
\approx34.17\%.
\]

\[
\mathrm{iOS}=\frac{230}{800}\times100\%=28.75\%.
\]

\[
\mathrm{AllInstances}=\frac{410+230}{1200+800}\times100\%
=32.00\%.
\]

**Không** lấy trung bình đơn giản của 34,17% và 28,75% để tính tổng: hai mẫu số **1.200 và 800** khác nhau. Tổng 32% là **weighted rate theo số instances**, không phải số người mới duy nhất trên hai hệ điều hành.

### 13.3. Theo channel trên hai nền tảng

~~~text
Paid:    (90 + 50) / (300 + 200) = 140 / 500 = 28.00%
Organic: (280 + 120) / (700 + 300) = 400 / 1000 = 40.00%
Unknown: (40 + 60) / (200 + 300) = 100 / 500 = 20.00%

TOTAL: (140 + 400 + 100) / (500 + 1000 + 500)
     = 640 / 2000 = 32.00%
~~~

Các hàng paid/organic chỉ có nghĩa như mô hình **đã có per-instance attribution được phép và đủ evidence**. Nếu iOS chỉ có aggregate postbacks, một dashboard thực không được tự sinh bảng per-instance như trên; phải dùng riêng nguồn aggregate và ghi khoảng tin cậy/giới hạn.

### 13.4. Theo first-open build

Android:

\[
\frac{240}{800}=30.00\%,\qquad
\frac{170}{400}=42.50\%.
\]

iOS:

\[
\frac{115}{500}=23.00\%,\qquad
\frac{115}{300}\approx38.33\%.
\]

Nếu một instance bắt đầu ở build cũ rồi update trước activation, nó vẫn ở **first-open build cohort** cũ. Một phép phân tích theo `activation_build` có thể trả khác số; đó là một câu hỏi **khác**, phải đổi tên metric và đơn vị.

### 13.5. Phần trăm thay đổi và điểm phần trăm

Chênh lệch Android first-open-build 4.2.1 − 4.2.0 là:

\[
42.50\%-30.00\%=12.50\;\text{điểm phần trăm}.
\]

Tăng tương đối nếu cùng định nghĩa và so nhóm:

\[
\frac{42.50-30.00}{30.00}\times100\%
\approx41.67\%.
\]

Đừng viết “tăng 41,67 điểm phần trăm”. Cũng **không** gọi mức tăng quan sát là **causal uplift** khi cohort mix khác nhau.

### 13.6. Conversion sau 24h khác 72h

Một instance first-open lúc T và activation ở T+36h là **non-converted ở 24h** nhưng **converted ở 72h**. Không kéo dài window rồi gọi đó là tăng UX performance. Đặt metric names `activation_local_24h_rate` và `activation_local_72h_rate`, hoặc chuyển sang survival/time-to-activation analysis nếu cần.

### 13.7. Cohort chưa trưởng thành làm sai conversion

Nếu report được chạy ngày 08/12 cho first-open trong ngày 07/12, những người mới có tối đa vài giờ hoạt động; tỷ lệ 72h thấp **do right censoring**. Chọn:

- Chỉ các cohorts đã mature và đã qua lateness grace.
- Hoặc báo **preliminary conversion as-of** với cột observation age.
- Không trộn preliminary và finalized rồi so như cùng điều kiện.

### 13.8. Khi numerator thiếu denominator

Một activation từ user đã bật analytics sau ngày first open có thể không có `first_open_observed` eligible; không được đếm vào tử nếu không có cohort anchor hợp lệ. Ghi **orphan activation**, phân tích coverage và nếu cần tạo **analytics-enrolled activation** metric khác. **Không tự chia activation count cho store installs**.

## 14. Truy vấn SQL mẫu: dựng first-open cohort đúng sự kiện

### 14.1. Giả định bảng canonical

Giả sử đội có bảng **`canonical_events`** với:

~~~text
event_id STRING
app_instance_id STRING
event_name STRING
definition_version STRING
occurred_at_utc TIMESTAMP
received_at_utc TIMESTAMP
platform STRING
app_id STRING
event_build STRING
acquisition_channel STRING
environment STRING
event_time_quality STRING
~~~

Chỉ chứa **events được phép** và đã qua privacy/schema checks. Mô hình ví dụ **không chạy truy vấn thật**, không có production dataset. Bảng channel per-instance chỉ xuất hiện nếu việc join attribution đã hợp lệ, khác với Apple aggregate-only reports.

### 14.2. SQL kiểu BigQuery Standard SQL

~~~sql
-- Teaching example: fields/partitions must match the real warehouse.
WITH first_opens AS (
  SELECT
    e.platform,
    e.app_id,
    e.app_instance_id,
    e.occurred_at_utc AS first_open_at,
    e.event_build AS first_open_build,
    COALESCE(e.acquisition_channel, 'unknown') AS channel
  FROM canonical_events AS e
  WHERE e.environment = 'production'
    AND e.event_name = 'first_open_observed'
    AND e.definition_version = 'first-open-v1'
    AND e.event_time_quality = 'valid'
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY e.platform, e.app_id, e.app_instance_id
    ORDER BY e.occurred_at_utc, e.received_at_utc, e.event_id
  ) = 1
),
mature_cohort AS (
  SELECT *
  FROM first_opens
  WHERE first_open_at >= TIMESTAMP '2026-12-01 00:00:00+00'
    AND first_open_at < TIMESTAMP '2026-12-08 00:00:00+00'
    AND TIMESTAMP_ADD(
          TIMESTAMP_ADD(first_open_at, INTERVAL 72 HOUR),
          INTERVAL 24 HOUR
        ) <= TIMESTAMP '2026-12-12 00:00:00+00'
),
qualified AS (
  SELECT
    c.platform,
    c.app_id,
    c.app_instance_id,
    MIN(a.occurred_at_utc) AS first_activation_at
  FROM mature_cohort AS c
  JOIN canonical_events AS a
    ON a.platform = c.platform
   AND a.app_id = c.app_id
   AND a.app_instance_id = c.app_instance_id
   AND a.environment = 'production'
   AND a.event_name = 'activation_qualified'
   AND a.definition_version = 'activation-local-v1'
   AND a.event_time_quality = 'valid'
   AND a.occurred_at_utc >= c.first_open_at
   AND a.occurred_at_utc
       < TIMESTAMP_ADD(c.first_open_at, INTERVAL 72 HOUR)
  GROUP BY c.platform, c.app_id, c.app_instance_id
)
SELECT
  c.platform,
  c.channel,
  COUNT(*) AS first_open_instances,
  COUNTIF(q.app_instance_id IS NOT NULL) AS activated_instances_72h,
  100 * SAFE_DIVIDE(
    COUNTIF(q.app_instance_id IS NOT NULL), COUNT(*)
  ) AS activation_local_72h_pct
FROM mature_cohort AS c
LEFT JOIN qualified AS q
  ON q.platform = c.platform
 AND q.app_id = c.app_id
 AND q.app_instance_id = c.app_instance_id
GROUP BY c.platform, c.channel
ORDER BY c.platform, c.channel;
~~~

Truy vấn là **một khung học tập**, không phải bộ xử lý privacy/identity production hoàn chỉnh. Cần bảo đảm `canonical_events` thực có schema tương ứng, current data quality policy, partition pruning/cost, consent deletions, timezone và versioned definitions. `QUALIFY` chọn first canonical row; khi dedup server đã đúng, kết quả tương đương. Report chỉ gồm các instance có **first-open hợp lệ**—không đại diện mọi installs.

### 14.3. Vì sao join theo app_instance + platform + app ID?

Một `app_instance_id` ngẫu nhiên có thể trùng cực hiếm hoặc bị giả; thêm `app_id/platform` làm rõ scope. Nếu có multi-environment IDs hoặc tenant-scoped ingestion, schema cần thêm environment/namespace phù hợp. Không join bằng raw email/device fingerprint, không join trên build vì **activation có thể xảy ra sau update**.

### 14.4. Vì sao timestamp của activation không lấy MIN ở toàn bộ đời app?

Nếu user activation lần đầu ở T+5 ngày, đó không phải conversion 72h. Truy vấn lọc `occurred_at` trong window **trước** khi chọn MIN. Vì vậy một app instance có activation T+5 ngày không thành converted trong 72h, dù sau này có retry event.

### 14.5. Maturity predicate nên là một view được duyệt

Ví dụ dùng grace 24h cho mọi instance. Hệ thực cần **watermark theo ingestion partition**, event-time skew policies và as-of revision; predicate giả định có 24h là đủ cho fixture. Với data arriving later, cần recalculation/restatement. **Không nói query chắc chắn “đã đầy đủ toàn bộ các event”**.

### 14.6. Xác nhận expected query output

Với synthetic canonical dataset đúng case, output phải cho:

~~~text
android / paid       300  90   30.00%
android / organic    700  280  40.00%
android / unknown    200  40   20.00%
ios     / paid       200  50   25.00%
ios     / organic    300  120  40.00%
ios     / unknown    300  60   20.00%

TOTAL                 2000 640 32.00%
~~~

**Không có dataset thật được chạy**: đây là **test oracle** nếu dữ liệu thực hành được seed tương ứng. Nếu số group query không khớp tổng, kiểm missing/duplicate rows, consent, event-time quality và mapping channel trước khi chỉnh SQL.

### 14.7. Câu SQL sai nhưng thường gặp

~~~sql
-- WRONG: counts events, not converted app instances.
SELECT
  COUNT(*) AS activation_events
FROM canonical_events
WHERE event_name = 'activation_qualified';

-- WRONG: numerator is users, denominator is SDK sessions.
-- WRONG: group by current build for historical first opens.
-- WRONG: joins store aggregate downloads to per-instance telemetry.
~~~

SQL hợp lệ cú pháp **không đồng nghĩa metric đúng nghĩa**. Mọi phép tính phải có semantics về **unit, eligibility, cohort anchor và first qualifying event**.

### 14.8. Business-server activation là metric riêng

Nếu muốn `activation_sync_confirmed_72h`, thay điều kiện activation bằng sự kiện canonical **server-verified ACK**, kiểm đúng operation owner và timestamp theo source đáng tin. Nếu server ingest ACK sau 72h dù local save trong 24h thì **local conversion = true**, **server-confirmed-72h = false**. Không làm sai lệch cả hai bằng cách sửa timestamp.

## 15. Thiết kế dashboard tăng trưởng di động có ý nghĩa

### 15.1. Dashboard không bắt đầu bằng một biểu đồ installs

Một bộ số tối thiểu:

1. Store-reported acquisition/downloads theo nguồn, **đặt riêng**.
2. Observed first-open app instances theo platform/build/channel/consent-defined coverage.
3. Sign-in/onboarding milestones nếu là bước liên quan.
4. Local activation conversion 24h/72h và time-to-first-value.
5. Server-confirmed sync conversion theo cohort.
6. Crash-free/ANR/hang, offline upload failures và data integrity.
7. Quota feature exposure, channel attribution quality và unknown share.
8. Data freshness, lost events, late arrivals, schema version và exclusions.

Không chỉ tối ưu activation rate bằng cách làm kém quyền riêng tư hoặc nới lỏng chuẩn biên bản hợp lệ.

### 15.2. Bố cục báo cáo đề xuất

~~~text
TOP: reporting period UTC, as-of time, metric definition version,
     eligibility, consent scope, freshness/watermark

ROW 1: store aggregates (separate) | observed first opens | 72h activation
ROW 2: funnel first open -> sign in -> first local save -> server ACK
ROW 3: Android vs iOS and first-open build cohorts
ROW 4: paid / organic / unknown, with attribution status
ROW 5: OS/device/locale/speed/offline segments where permitted
ROW 6: duplicates, orphan events, bad timestamps, missing builds
ROW 7: release changes, known bugs, backend deployments and limits
~~~

Đặt **denominator và raw counts** cạnh phần trăm, ví dụ `410/1.200 (34,17%)`; một biểu đồ chỉ có 34,17% không cho biết n nhỏ hay lớn.

### 15.3. Filter thay vì group sai

Mỗi tile cần bộ filter:

| Bộ lọc | Có ích | Cẩn trọng |
| --- | --- | --- |
| First-open date | So cohort D0→D3 | Cần maturity |
| Platform | Android/iOS | Không trộn store definitions |
| First-open build | So trải nghiệm lúc acquisition | Activation có thể trên build mới |
| Activation build | Chẩn đoán release gặp lỗi tại save | Không thay cohort anchor |
| Channel mapping | So paid/organic/unknown | Unknown không phải organic |
| Distribution source | Google Play/App Store/TestFlight | Test data không vào production |
| OS/device class | Debug lỗi quyền/storage | Sample nhỏ, privacy risks |
| Country/locale | UX localization phù hợp | Không suy tenant rights |
| Consent/measurement eligibility | Hiểu coverage | Không deanonymize opt-out |

### 15.4. Attribution quality phải có biểu đồ

Giả sử iOS có tỷ lệ `unknown=300/800=37.50%`, Android `unknown=200/1200≈16.67%`. Đây có thể phản ánh **privacy/reporting models khác nhau**, không phải iOS marketing thất bại. Khi unknown share tăng, nên xem data collection/attribution coverage, campaign tagging và policy changes; không tự lấp bằng fingerprinting.

### 15.5. Conversion theo phiên bản bị ảnh hưởng bởi cohort mix

Android 4.2.1 có 42,50% so với 4.2.0 30,00%, iOS 4.2.1 có 38,33% so 4.2.0 23,00%. Phải kiểm:

- % paid/organic/unknown trong từng build (chưa có ở fixture).
- OS/device, form complexity, account types.
- Server availability và release timing.
- Instrumentation/definition versions có đổi không.
- People with consent trong cohort.

**Không** lấy số tăng này làm proof-of-causality hoặc quyết định cắt campaign khi chưa đủ join/coverage.

### 15.6. Statistical uncertainty và cỡ mẫu

Với cohort 10 app instances, 4 activated là 40%, nhưng khoảng bất định lớn hơn cohort 10.000 có cùng tỷ lệ. Sessions cùng user không độc lập. Khi so channel/build, cần kiểm minimum sample size/intervals/experiment design phù hợp; không thực hiện t-test tùy ý trên events của cùng app instance rồi gọi independent users.

### 15.7. Simpson's paradox qua một ví dụ độc lập

Đây là **ví dụ số học riêng**, không là dữ liệu FieldOps:

| Nhóm người dùng | Treatment activated/instances | Control activated/instances |
| --- | --- | --- |
| Nhu cầu cao | 70/100 = 70% | 16/20 = 80% |
| Nhu cầu thấp | 10/100 = 10% | 40/200 = 20% |
| **Tổng** | **80/200 = 40%** | **56/220 ≈ 25,45%** |

Treatment **thấp hơn control trong cả hai nhóm**, nhưng **tổng cao hơn** vì tỷ trọng nhu cầu cao lớn hơn. Đây là lý do không kết luận một UX/SDK change làm tăng activation từ aggregate rate khi cơ cấu người dùng khác.

### 15.8. Funnel là dữ liệu, không phải giấy phép thu thập

Đội có thể muốn drill-down tới ảnh/biên bản cá nhân để “hiểu người dùng bỏ ở bước nào”, nhưng phải data-minimize. Sử dụng **enum lỗi/step + count** và session/application scope có consent, không đưa nội dung khách hàng/ảnh/địa chỉ vào analytics. Dashboard cho ban lãnh đạo chỉ cần **aggregates đủ điều kiện**, có cell suppression đối với nhóm quá nhỏ khi policy yêu cầu.

## 16. Data integrity và kích hoạt ngoại tuyến phải cùng tồn tại

### 16.1. Vì sao activation predicate phải kiểm durable save?

Nếu app gửi `activation_qualified` ngay khi user bấm nút `Save`, có thể xảy ra:

- Validation thất bại.
- Local DB đầy, transaction rollback.
- Tệp ảnh gốc chỉ được lưu trong temporary cache rồi bị hệ điều hành dọn.
- Scene/Activity bị hủy trước commit.
- Account owner bị đổi trong lúc save.

Tất cả khiến **không có biên bản hợp lệ bền**, nên không được tính activation. **UX success** và analytics phải dựa vào **business commit** chứ không vào button click.

### 16.2. Biên bản cần có owner và version

Fixture:

~~~text
TENANT-NORTH / TECH-A
JOB-OPS-042 revision=3
photos: nine original pending synthetic assets in QA run
operationId=OP-OPS-042-1
outbox=PENDING
network=OFFLINE
~~~

Nếu app cũ có **36 biên bản, 9 ảnh gốc pending**, bản mới vẫn phải giữ các dữ liệu đó qua update; một activation event không được gắn user B/tenant khác khi A logout, và không được coi biên bản mới tạo hợp lệ khi file original bị xóa.

### 16.3. Điều kiện qualified activation

Một record đủ điều kiện khi:

1. Auth/session hoặc guest policy hợp lệ cho owner.
2. Required business fields đã qua validation.
3. Draft/job có stable local ID.
4. Local transaction commit thành công.
5. Durable photo originals (nếu feature yêu cầu) đã được staged an toàn.
6. Record có trạng thái local hợp lệ và có thể mở lại sau process death.
7. Nếu là first qualifying record trên app instance/definition, activation milestone được tạo một lần.

**Không** yêu cầu server ACK cho local activation vì đó là một mốc khác; cũng không tính hoạt động “đã sync” từ việc job có trạng thái `ENQUEUED`.

### 16.4. Quy trình offline → online

~~~mermaid
flowchart TD
    EDIT["User completes valid job offline"] --> SAVE["DB + original staged durable commit"]
    SAVE --> ACT["Local activation qualified once if permitted"]
    SAVE --> OUTBOX["Business upload outbox PENDING"]
    OUTBOX --> NETWORK{"Network available?"}
    NETWORK -->|No| HOLD["Retain data, retry later"]
    NETWORK -->|Yes| POST["Send same stable operation ID"]
    POST --> ACK{"Canonical server ACK?"}
    ACK -->|No/timeout| HOLD
    ACK -->|Yes| CONF["Server sync confirmed"]
    CONF --> CLEAN["Cleanup eligible by retention policy"]
~~~

App analytics outbox và business upload outbox có **khác số lần retry/ACK, retention và privacy policy**. Lỗi gửi analytics không cản business save, còn lỗi server upload không được xóa ảnh original.

### 16.5. Process death không được biến activation thành hai

Một lần `Save` commit rồi Activity/scene bị terminate. Sau relaunch:

- Record local còn, owner đúng.
- App không tự gán 1 biên bản cũ thành **first new activation** lần nữa.
- Analytics outbox nếu chưa gửi thì gửi lại **cùng event_id**.
- Server semantic uniqueness theo instance/definition.
- User không cần bấm Save lại chỉ để “được ghi nhận”.

### 16.6. User A logout rồi B login

Một callback Save của A đến sau khi B đăng nhập phải:

- Không hiển thị A record trong B UI.
- Không ghi business data dưới owner B.
- Không dùng B token để upload A operation.
- Không gắn `activation_qualified` như hành động mới của B.
- Nếu analytics được phép, event dùng **app instance** scope và metadata không chứa raw account/tenant; account attribution là metric khác cần kiểm soát.

Backend phải xác thực object/tenant, không dựa vào `app_build` hoặc client analytics event để cấp quyền.

### 16.7. Một local activation chưa chắc tạo giá trị server

Một biên bản được lưu offline nhưng không bao giờ sync có thể đủ cho **local activation** nhưng thất bại ở **server-confirmed conversion**. Khi phân tích business value, cần xem:

- Local save success conversion.
- Server sync ACK conversion với cửa sổ thời gian riêng.
- Pending outbox age/retries.
- User retention và khả năng hoàn thành công việc.

Đừng nâng số server conversions bằng cách dùng local events thay cho ACK, cũng đừng loại offline users khỏi mọi metric khi sản phẩm có offline-first use case.

### 16.8. Conversion rate không được mua bằng data loss

Nếu một bản release gửi activation event sớm hơn nhưng làm mất 1/9 ảnh pending, **growth dashboard có thể trông tốt lên** trong khi sản phẩm hỏng. Đặt **data integrity release gate**:

\[
\mathrm{PendingOriginalRetention}=\frac{8}{9}\times100\%
\approx88.89\%\quad\Rightarrow\quad\mathrm{FAIL}.
\]

Khi required invariant là **9/9 ảnh gốc tồn tại trước server ACK**, 8/9 là **NO GO** cho release, không phải một “conversion improvement” hợp lệ.

## 17. Kế hoạch QA instrumentation trước và sau phát hành

### 17.1. Test event contract như API public

Event taxonomy là contract giữa Android/iOS, backend, data warehouse, marketing, privacy và product. Mọi thay đổi tên/meaning/identity/window ảnh hưởng historical reports. Áp:

1. Schema/definition review trước khi thêm event.
2. Unit tests trigger predicate và boundary 72h.
3. Integration tests event outbox, dedup, ingest, quarantine.
4. UI tests trên Android/iOS cho first interactive open vs resume.
5. Network offline/fault-injection.
6. Consent denied/deferred/revoked.
7. Android/iOS version/build, distribution test environment.
8. Data QA downstream cohort query/raw-count reconciliation.

Không đánh dấu test PASS nếu chỉ có SDK API call trong source mà chưa kiểm canonical event và actual timing.

### 17.2. Android release-like testing

QA cần kiểm:

- Fresh install từ đúng test distribution; observed first open một lần.
- Rotation, process death, force stop, background/foreground, deep link/notification start.
- Version 4.2.0→4.2.1 giữ app-instance, không ghi first-open mới.
- Offline save Room commit, local activation một lần.
- WorkManager retry/outbox ACK-loss và app update khi queue còn.
- Analytics collection denied làm app vẫn lưu biên bản.
- Play Referrer khi channel và API hỗ trợ; unsupported path ra `unknown`.
- Release/minified build đúng `applicationId`, source/SDK config và `environment`.

Tránh gửi QA/test events vào Firebase/warehouse production. Nếu test cần dùng production-like configuration, có **sandbox app IDs/SDK env labels và lọc bằng chứng**.

### 17.3. iOS release-like testing

- Xcode archive/TestFlight/App Store test path theo quyền thực.
- First interactive screen sau SwiftUI `scenePhase`/UIKit scene activation.
- Multi-scene/relaunch không duplicate first open.
- App update giữ marker, reinstall/backup có behavior đúng semantics đã công bố.
- Core Data/SwiftData/SQLite commit fail không tạo activation.
- Offline background URLSession/BGTaskScheduler không ảnh hưởng business save.
- ATT/analytics consent/IDFA/attribution policy được kiểm.
- Aggregate-only attribution không bị gắn giả per-instance campaign.
- `CFBundleShortVersionString/CFBundleVersion` được ghi đúng release artifact.

**Không** dùng TestFlight “first opens” cộng vào App Store production first opens. TestFlight testers có selection bias và distribution source khác.

### 17.4. Thử các thời điểm lỗi

~~~text
T0: first interactive screen visible
T1: local first-open marker transaction opens
T2: marker and outbox event committed
T3: analytics background send starts
T4: backend commit succeeds
T5: ACK arrives

Fault injection:
  crash before T2 -> no partial marker/queue state
  crash after T2 -> one event replayable
  timeout after T4 -> retry SAME event_id
  concurrent T0 -> unique first-open per instance
  revoked consent before T3 -> do not transmit
~~~

Thử timing bằng **fake clock** và deterministic transactions; không cần cố tạo crash trên user production. Một dữ liệu kinh doanh đã lưu phải bền qua mọi lỗi analytics ở các mốc.

### 17.5. Synthetic events có test_mode rõ

Một test event cần `environment=staging/internal_test` và được ingest vào dataset test. Dù client gửi `is_test_event=false`, backend không được tin một flag do user tùy ý tạo để đưa event vào production. Trust boundary cần dựa **app credential/distribution config và server routing được quản** phù hợp.

Nếu cần synthetic production canary, phải có policy/authorization, tách khỏi metric chính bằng server-recognized test identity và evidence audit; không âm thầm sửa denominator từ test traffic.

### 17.6. Kiểm consistency giữa SDK providers

Firebase Analytics hoặc một SDK khác có thể **tự động thu `first_open`** theo định nghĩa của họ (tùy platform/SDK), khác `first_open_observed` của bài. Đừng phát custom event tên trùng rồi cộng cả hai vào acquisition funnel. **Đọc auto-collected definitions của SDK đang dùng**, map event vào canonical taxonomy có source và version thay vì giả tương đương.

### 17.7. Phát hiện release regression

Sau khi tung 4.2.1:

- Monitor missing first-open build/identity.
- So duplicate first-open rate trước/sau.
- So conversion theo mature cohorts và first-open build.
- Theo dõi backend API failures/DB saves.
- So distribution/channel mix/consent coverage.
- Điều tra crash trên màn first interactive hoặc save.
- Ghi change events: SDK version, schema, remote config, attribution mapping.

Nếu số first opens giảm đột ngột sau SDK update nhưng store downloads không đổi, **nghi instrumentation/consent/init trước** khi kết luận marketing kém.

### 17.8. Tiêu chuẩn ký nhận instrumentation

Một event launch đạt khi:

- Từ điển event được product/data/mobile/privacy ký.
- Trigger/identity/window/consent có unit tests.
- Outbox/ingest idempotency chạy qua fault injection.
- Dashboard SQL/raw counts và timestamps được đối soát.
- Android/iOS test evidence trên đúng release-like build.
- Không lộ PII và không làm chậm business flow.
- Có monitor data quality và owner xử lý khi deploy.

## 18. Hai mươi bốn phản mẫu gây sai lệch mobile growth

### 18.1. Gọi app launch là install

**Sai:** app có thể tải nhưng không mở, cài lại, update, mở từ backup. **Đúng:** store aggregates và client first-open là hai nguồn khác nhau.

### 18.2. Ghi first-open mỗi lần onResume/scenePhase.active

**Sai:** lifecycle callback xảy ra nhiều lần. **Đúng:** first interactive milestone và durable once-only marker.

### 18.3. Coi cài lại là người mới hoàn toàn

**Sai:** app instance mới không chứng minh human mới. **Đúng:** đặt tên unit theo instance và identity policy rõ.

### 18.4. Ghép Android/iOS theo email hoặc fingerprint không có quyền

**Sai:** vi phạm privacy/identity scope. **Đúng:** metric cross-device riêng, chỉ khi quyền và cơ sở phù hợp.

### 18.5. Gộp iOS App Store downloads và Android Play installs làm một denominator

**Sai:** metric definitions/populations khác nhau. **Đúng:** báo store aggregates riêng và định nghĩa rõ nếu muốn so sánh.

### 18.6. Gán unknown attribution thành organic

**Sai:** mất dữ liệu kênh paid/referral/private attribution không đồng nghĩa organic. **Đúng:** unknown/unattributed với coverage rõ.

### 18.7. Dùng `distribution_source=google_play` thay paid/organic

**Sai:** store phân phối không chứng minh nguồn thu hút. **Đúng:** hai trường riêng.

### 18.8. Ghi raw Play referrer/deep-link URL vào analytics

**Sai:** có thể lộ token, email/PII và bị giả mạo. **Đúng:** allowlisted campaign key và trusted attribution provenance.

### 18.9. Fingerprint khi người dùng không cấp ATT/IDFA

**Sai:** lách quyền riêng tư. **Đúng:** tuân Apple/Google policies, dùng aggregate measurement hoặc unknown.

### 18.10. Tự backfill sự kiện trước consent

**Sai:** vi phạm product data policy giả định. **Đúng:** analytics-enrolled milestone riêng, không giả true first-open.

### 18.11. Coi click Save là activation

**Sai:** validation/DB commit/file staging có thể fail. **Đúng:** qualified durable business state.

### 18.12. Coi offline save là server ACK

**Sai:** local state chưa chứng minh backend đã commit. **Đúng:** local activation và server-confirmed sync riêng.

### 18.13. Đếm retry như nhiều activation

**Sai:** WorkManager/background send có thể gửi lại. **Đúng:** event_id cố định, semantic uniqueness backend.

### 18.14. Ghi flag “first-open sent” trước khi enqueue event

**Sai:** crash tạo missing event vĩnh viễn. **Đúng:** atomic marker + outbox insert, replay an toàn.

### 18.15. Dùng server received time thay event occurred time

**Sai:** offline events có thể đến sau cửa sổ. **Đúng:** event-time window + skew validation + watermark.

### 18.16. Tin mọi đồng hồ thiết bị và bỏ qua clock skew

**Sai:** date/time người dùng chỉnh, TZ thiếu, network delay. **Đúng:** time quality/quarantine/known uncertainty.

### 18.17. So cohort mới chưa đủ 72h với cohort đã mature

**Sai:** right-censoring khiến conversion mới thấp giả. **Đúng:** mature-only hoặc preliminary as-of có nhãn.

### 18.18. Thay first-open build bằng latest build

**Sai:** update làm chuyển người dùng sang cohort khác. **Đúng:** first-open build immutable, activation build riêng.

### 18.19. Cộng hai bảng marginal thành channel×build

**Sai:** không có cross-tab dữ liệu. **Đúng:** chỉ group/join khi có sự kiện hợp lệ cho từng chiều.

### 18.20. Tính conversion bằng số activation events / sessions

**Sai:** lệch đơn vị và duplicate. **Đúng:** instances có activation đầu tiên / eligible first-open instances.

### 18.21. Coi conversion tăng là A/B uplift chắc chắn

**Sai:** channel/device/consent mix có thể khác, Simpson's paradox. **Đúng:** experiment hoặc phân tích nhiễu.

### 18.22. Trộn debug/TestFlight vào production

**Sai:** test cohorts không đại diện users thực. **Đúng:** environment tags, server-side enforcement và QA filtering.

### 18.23. Xóa business pending files để giảm telemetry storage

**Sai:** analytics không có quyền hy sinh ảnh chưa ACK. **Đúng:** outboxes tách riêng, retention/cleanup đúng.

### 18.24. Đổi định nghĩa activation trong SQL mà không version/audit

**Sai:** historical trend đổi nghĩa âm thầm. **Đúng:** definition version, restatement policy, ký nhận và QA.

## 19. Ma trận 64 ca thử thiết kế và đo mobile acquisition/activation

### 19.1. Một test record phải có đầy đủ oracle

~~~text
test_id:
app_platform / app_id / first_open_build / activation_build:
environment / distribution_source / channel_status:
app_instance_id (synthetic test-scoped):
consent_state / event_time / received_time:
input fixture / steps / device and network:
expected events and canonical records:
actual observed events and canonical records:
status: PASS | FAIL | BLOCKED | NOT_RUN | N/A
evidence reference / owner / tested_at:
~~~

**Expected** trong bảng là **oracle**, không phải báo cáo đã chạy. Không đánh PASS khi chưa kiểm app/device/ingest/SQL tương ứng; nếu backend/portal hoặc quyền privacy không cho kiểm, ghi **BLOCKED** và làm rõ giới hạn.

### 19.2. Nhóm A — cài đặt, mở lần đầu và vòng đời

| ID | Fixture / thao tác | Expected và bằng chứng | Phạm vi |
| --- | --- | --- | --- |
| GAT-01 | Store báo một download nhưng app chưa mở | Không có client `first_open_observed` từ máy đó | Install/open |
| GAT-02 | Android fresh install → màn đầu tương tác, consent đủ | Một first-open canonical, đúng versionCode | Android |
| GAT-03 | iOS fresh install → màn đầu tương tác, collection đủ | Một first-open canonical, đúng CFBundleVersion | iOS |
| GAT-04 | Activity rotation/recreation nhiều lần | Không duplicate first open | Android lifecycle |
| GAT-05 | SwiftUI scenePhase active nhiều lần | Không duplicate first open | iOS lifecycle |
| GAT-06 | Process kill sau local first-open outbox commit | Cùng event ID được replay một lần canonical | Durability |
| GAT-07 | Crash trước marker/outbox transaction commit | Không có trạng thái “sent=true” mà event mất | Atomicity |
| GAT-08 | Hai callbacks first open đồng thời | Unique instance marker và canonical event | Race |
| GAT-09 | App update Android 420100→420101 | Không tạo instance/first-open mới | Upgrade |
| GAT-10 | App update iOS build120→121 | Không tạo instance/first-open mới | Upgrade |
| GAT-11 | Uninstall/reinstall theo app-instance policy | Kết quả đúng semantics đã công bố, không gọi unique human | Reinstall |
| GAT-12 | Backup/restore thiết bị | Marker/instance behavior được kiểm theo policy, không đoán | Restore |
| GAT-13 | User A logout/B login cùng app instance | App-instance funnel không tự chia hai humans | Identity |
| GAT-14 | Same human Android+iOS | Hai app instances, không cross-device join trái quyền | Identity |
| GAT-15 | Startup crash trước interactive milestone | Chẩn đoán riêng, không giả event first-open | Coverage |
| GAT-16 | TestFlight/debug first open | Không được đưa vào production acquisition | Environment |

### 19.3. Nhóm B — consent, source và attribution

| ID | Fixture / thao tác | Expected và bằng chứng | Phạm vi |
| --- | --- | --- | --- |
| GAT-17 | Collection chưa được phép ở first open | Không gửi optional event | Consent |
| GAT-18 | Consent cho phép sau hai ngày | `analytics_first_observed_open`, không backfill first-open trái policy | Consent |
| GAT-19 | User thu hồi consent khi analytics queue pending | Ngừng gửi/purge theo policy, business save vẫn chạy | Consent |
| GAT-20 | Tracking iOS không được cho phép | Không dùng IDFA/fingerprint bypass | Privacy |
| GAT-21 | Chỉ có App Store aggregate attribution | Không giả per-instance campaign join | iOS attribution |
| GAT-22 | Play Referrer có campaign hợp lệ và được phép | Normalize thành allowlisted channel/provenance | Android attribution |
| GAT-23 | App cài ngoài Google Play | Referrer unavailable→unknown, không tạo Play event giả | Distribution |
| GAT-24 | Raw deep link chứa signed token | Không log URL/token trong analytics | Privacy |
| GAT-25 | Không có channel evidence | `unknown/unattributed`, không thành organic | Attribution |
| GAT-26 | Distribution source=google_play và paid ad | Giữ source/store và channel/paid riêng | Taxonomy |
| GAT-27 | Entry surface=email link sau paid install | Không overwrite acquisition channel | Source semantics |
| GAT-28 | Attribution trả về sau first open | Có provenance/as-of/restatement rule | Late attribution |
| GAT-29 | Campaign mapping v1→v2 | Version taxonomy và ghi metric revision | Governance |
| GAT-30 | Analytics payload có raw email/GPS | Reject/quarantine hoặc sanitize theo policy | Privacy |
| GAT-31 | Consent scope cho SDK khác nhau | Không tự trộn events từ SDK không đủ quyền | Provider |
| GAT-32 | Synthetic TestFlight attribution | Không ảnh hưởng production paid/organic counts | Environment |

### 19.4. Nhóm C — activation, event time và delivery

| ID | Fixture / thao tác | Expected và bằng chứng | Phạm vi |
| --- | --- | --- | --- |
| GAT-33 | Bấm Save nhưng validation thất bại | Không có `activation_qualified` | Predicate |
| GAT-34 | DB transaction rollback | Không có activation dù UI đã bấm Save | Durability |
| GAT-35 | Valid job commit offline, original staged durable | Một local activation khi collection allowed | Offline |
| GAT-36 | Save record có file ảnh chỉ ở temp cache | Không qualify nếu yêu cầu durable original | Predicate |
| GAT-37 | Hai biên bản hợp lệ trên cùng instance | Một activation canonical cho definition | Idempotency |
| GAT-38 | Event send thành công nhưng ACK response mất | Retry cùng event ID, một canonical row | Delivery |
| GAT-39 | Client retry tạo event ID mới cùng activation | Semantic unique constraint chặn duplicate | Dedup |
| GAT-40 | Worker gửi activation trước first-open event | Reconcile theo event-time, không gắn sai | Ordering |
| GAT-41 | Activation lúc T+71:59:59 | Count converted 72h | Boundary |
| GAT-42 | Activation đúng T+72:00:00 | Not converted theo upper-bound nửa mở | Boundary |
| GAT-43 | Activation lúc T−1 giờ do clock skew | Quarantine/time-quality, không tính | Clock |
| GAT-44 | Client offline 30h, event đến muộn | Dùng occurred time khi hợp lệ, có watermark | Freshness |
| GAT-45 | Cohort 07/12 chạy report 08/12 | Preliminary hoặc exclude, không gọi mature | Censoring |
| GAT-46 | 36 jobs/9 original pending trước app update | Business state bền, analytics không dọn file | Data |
| GAT-47 | Network HTTP 503, worker retry | Operation ID và local activation không nhân đôi | Backend |
| GAT-48 | Server commit nhưng business ACK thất lạc | Server sync confirmed chỉ khi canonical ACK được xác nhận, không duplicate | Sync |

### 19.5. Nhóm D — versioning, số học, governance và release gates

| ID | Fixture / thao tác | Expected và bằng chứng | Phạm vi |
| --- | --- | --- | --- |
| GAT-49 | First open Android build420100, activation 420101 | Cohort theo 420100, activation_build=420101 | Version |
| GAT-50 | iOS 120→121 trong cùng instance | Cohort first-open 120 bất biến | Version |
| GAT-51 | Android 410 activated/1.200 first opens | Conversion ≈34,17% | Math |
| GAT-52 | iOS 230 activated/800 first opens | Conversion 28,75% | Math |
| GAT-53 | Hai platform 640/2.000 instances | Weighted conversion 32,00%, không unique humans | Math |
| GAT-54 | Android paid 90/300 | 30,00%; channel từ evidence giả định hợp lệ | Channel |
| GAT-55 | iOS unknown 60/300 | 20,00%; không gán organic | Channel |
| GAT-56 | Android 420100: 240/800 | 30,00%, đúng first-open build | Version |
| GAT-57 | Android 420101: 170/400 | 42,50%, không tự kết luận causal | Version |
| GAT-58 | Chỉ có channel margins và build margins | Không suy ra cross-tab channel×build | Data logic |
| GAT-59 | Store report 1.450 downloads, SDK 1.200 first opens | Không tính “abandoners=250” thiếu linkage | Store/SDK |
| GAT-60 | Analytics clock/timezone thiếu offset | Reject/quarantine, không giả UTC | Data quality |
| GAT-61 | Ingest schema event_name không có allowlist | Quarantine/reject, không biến thành activation | Contract |
| GAT-62 | SQL numerator events, denominator sessions | FAIL, sửa cùng đơn vị app instances | SQL |
| GAT-63 | 8/9 original files còn trước server ACK | Data release gate FAIL dù activation đẹp | Integrity |
| GAT-64 | Final dashboard/cohort definition review | Owner/consent/build/channel/window/lineage PASS | Release |

### 19.6. Trạng thái rõ nghĩa

| Status | Khi sử dụng | Có vượt mandatory gate? |
| --- | --- | --- |
| **PASS** | Test đã chạy, expected=observed, evidence đúng build/source | Có, trong phạm vi test |
| **FAIL** | Có bằng chứng sai milestone, privacy, data hoặc metric | Không |
| **BLOCKED** | Thiếu quyền/SDK/device/source để xác minh | Không |
| **NOT_RUN** | Chưa thực hiện | Không |
| **N/A** | Kiến trúc/scope không áp dụng, có rationale | Không được coi như PASS |
| **ACCEPTED_RISK** | Exception theo policy được duyệt, owner/expiry | Không biến P0/privacy violation thành PASS |

Nếu **63/64 PASS** mà `GAT-63` FAIL do mất original trước ACK, bản release vẫn **NO GO**. Nếu `GAT-20` FAIL do tracking trái quyền, không thể khắc phục bằng cách “bỏ cohort đó khỏi báo cáo”.

### 19.7. Unit tests toán học (Kotlin)

~~~kotlin
import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertNull
import kotlin.test.assertTrue

class ActivationMetricTest {
    fun conversionPct(activated: Int, firstOpens: Int): Double? {
        if (firstOpens <= 0 || activated !in 0..firstOpens) return null
        return 100.0 * activated / firstOpens
    }

    @Test
    fun counts_instances_not_sessions() {
        assertTrue(abs(conversionPct(410, 1200)!! - 34.1666667) < 0.001)
        assertTrue(abs(conversionPct(230, 800)!! - 28.75) < 0.001)
        assertTrue(abs(conversionPct(640, 2000)!! - 32.0) < 0.001)
    }

    @Test
    fun zero_eligible_first_opens_is_not_zero_conversion() {
        assertNull(conversionPct(0, 0))
    }
}
~~~

Đây là phép tính trên **fixture**, không phải implementation của một Analytics SDK hoặc kết quả test đã chạy. Project thực cần dependencies, import và test task tương ứng; versioned cohort logic/consent/time must be validated separately.

### 19.8. Unit tests boundary (Swift)

~~~swift
import Foundation
import XCTest

func qualifiesWithin72h(firstOpen: Date, activation: Date) -> Bool {
    let delta = activation.timeIntervalSince(firstOpen)
    return delta >= 0 && delta < 72 * 60 * 60
}

final class ActivationWindowTests: XCTestCase {
    func testBoundary() {
        let t0 = Date(timeIntervalSince1970: 1_700_000_000)
        XCTAssertTrue(
            qualifiesWithin72h(firstOpen: t0, activation: t0.addingTimeInterval(71 * 3600))
        )
        XCTAssertFalse(
            qualifiesWithin72h(firstOpen: t0, activation: t0.addingTimeInterval(72 * 3600))
        )
        XCTAssertFalse(
            qualifiesWithin72h(firstOpen: t0, activation: t0.addingTimeInterval(-60))
        )
    }
}
~~~

Ví dụ Swift xác minh **logic cửa sổ nửa mở**; với dữ liệu mobile thật phải thêm time-quality check (client clock skew), event identity, consent và cohort maturity. Không dùng kết quả hàm này để thay server ACK/authorization.

### 19.9. Kiểm schema/consent ở nơi ingest

Một integration suite nên gửi payloads:

- Missing `event_id`.
- Duplicate cùng ID/cùng hash.
- Duplicate cùng ID/khác hash.
- Two activation events khác ID nhưng cùng `app_instance+definition`.
- `event_name` không thuộc allowlist.
- `campaign_key` chứa raw token.
- `event_time` trong tương lai xa.
- `environment=internal_test` vào endpoint production.
- SDK event sau khi user rút consent.

Expected: **reject/quarantine/dedup** theo spec, không tạo sai canonical cohort. Sau đó so actual warehouse rows với expected test dataset, không chỉ HTTP 2xx.

## 20. Case study nghiệm thu: FieldOps Mobile, acquisition tuần 01–07/12/2026

### 20.1. Mục tiêu mô phỏng

Nhóm muốn trình bày một bảng **first-open → first durable job saved in 72h** trên Android/iOS, tách channel và release build, đồng thời trả lời khi nào cần **dừng phát hành** nếu event pipeline báo conversion tốt hơn nhưng nghiệp vụ mất dữ liệu.

Case dùng **app-instance cohort**, không đo unique humans và không phát biểu về số người thật đã tải/cài trong store. Source attribution giả định đã được kiểm quyền và mapped đúng. Các con số không phát sinh từ một trang Google Play, ASC, Firebase hoặc cơ sở dữ liệu thực tế.

### 20.2. Định nghĩa đã ký trước khi xem số

~~~yaml
metric_id: activation_local_72h_rate
definition_version: activation-local-v1
cohort_event: first_open_observed
cohort_definition_version: first-open-v1
unit: eligible_app_instance
cohort_start_utc: "2026-12-01T00:00:00Z"
cohort_end_exclusive_utc: "2026-12-08T00:00:00Z"
activation_window_hours: 72
upper_bound: exclusive
allowed_lateness_hours: 24
earliest_final_snapshot_utc: "2026-12-12T00:00:00Z"
environment: production_synthetic_fixture
platforms: [android, ios]
business_predicate: "first valid job durable local commit"
server_ack_required_for_local_activation: false
store_reported_install_as_denominator: false
cross_device_identity_join: false
~~~

Một metric definition cần được dùng **nguyên vẹn** ở Android instrumentation, iOS instrumentation, backend canonical warehouse, SQL và dashboard. Nếu muốn đếm server ACK, tạo định nghĩa khác; không âm thầm đổi predicate sang “upload thành công”.

### 20.3. Bộ fixture 2.000 app instances

| Platform | First opens | Activated ≤72h | Unconverted ≤72h | Local rate |
| --- | ---: | ---: | ---: | ---: |
| Android | 1.200 | 410 | 790 | **34,1667%** |
| iOS | 800 | 230 | 570 | **28,7500%** |
| **Tổng** | **2.000** | **640** | **1.360** | **32,0000%** |

Điều kiện đúng số:

\[
1200=410+790,\qquad800=230+570,\qquad2000=640+1360.
\]

Không hiểu **790/570** là user churn 100%: họ có thể kích hoạt sau 72h, chưa được quan sát, rút consent hoặc đã sử dụng một tính năng khác. Đây là **không có activation_qualified trong window theo cohort được quan sát**, không phải kết luận về ý định hay năng suất cá nhân.

### 20.4. Báo cáo channel

~~~text
ANDROID:
  paid      90 / 300 = 30.00%
  organic  280 / 700 = 40.00%
  unknown   40 / 200 = 20.00%
  total    410 / 1200 = 34.17%

IOS:
  paid      50 / 200 = 25.00%
  organic  120 / 300 = 40.00%
  unknown   60 / 300 = 20.00%
  total    230 / 800 = 28.75%

ALL INSTANCES:
  paid     140 / 500 = 28.00%
  organic  400 / 1000 = 40.00%
  unknown  100 / 500 = 20.00%
  total    640 / 2000 = 32.00%
~~~

Trong hệ thật, paid/organic theo từng app instance chỉ có thể báo nếu attribution cung cấp **linkage được phép**. Nếu iOS attribution aggregate-only thì **không tạo bảng này bằng cách nội suy**; giữ cột missing hoặc chuyển sang báo cáo tổng hợp riêng.

### 20.5. Báo cáo version first-open

~~~text
ANDROID:
  4.2.0 / code 420100: 240 / 800 = 30.00%
  4.2.1 / code 420101: 170 / 400 = 42.50%

IOS:
  4.2.0 / build 120: 115 / 500 = 23.00%
  4.2.1 / build 121: 115 / 300 = 38.333...%
~~~

Hai bảng channel/version có cùng totals nhưng **thiếu cross table**. Một dashboard đưa “paid Android 4.2.1 conversion = 45%” mà không có dữ liệu join là **số bịa**.

### 20.6. Một hành trình minh họa có update giữa kỳ

~~~text
app_instance_id: synthetic-instance-A42
platform: android
2026-12-02T08:00:00Z first_open_observed on 4.2.0 / 420100
2026-12-03T07:00:00Z app_version_changed to 4.2.1 / 420101
2026-12-03T10:00:00Z first valid job committed locally
2026-12-03T10:00:00Z activation_qualified event E-A42
2026-12-03T10:02:00Z backend receives E-A42
2026-12-03T11:00:00Z backend confirms sync with OP-OPS-042-1
~~~

**Time-to-activation = 26 giờ** (02/12 08:00→03/12 10:00). Instance thuộc cohort **Android first-open build420100**, activation event mang **build420101**, và server sync confirmation là một milestone khác sau đó.

### 20.7. Một lần retry không tạo activation mới

Giả sử backend nhận event `E-A42` nhưng response mất, client retry cùng event ID hai lần. Canonical result phải vẫn có:

~~~text
raw delivery attempts: 3
canonical activation_qualified events: 1
converted app instances: 1
business operationId: OP-OPS-042-1
server business side effects: 1 under idempotency ledger
~~~

Hai hệ idempotency **khác nhau**: analytics event ID bảo vệ đếm metrics, business operation ID bảo vệ việc tạo biên bản/ảnh phía server. Nếu sửa chỉ analytics còn backend tạo duplicate business records thì sản phẩm vẫn lỗi.

### 20.8. Một user không consent tại first open

App instance `synthetic-instance-B07` mở ngày 02/12 nhưng collection chưa được phép. Người dùng đồng ý ngày 04/12, khi đó:

- **Không** gửi first-open ngược ngày 02/12 trái policy.
- Có thể ghi `analytics_first_observed_open` ngày 04/12.
- Không đặt B07 vào cohort `first_open_observed` của bài bằng cách gán ngày 04/12 là ngày cài.
- Không suy B07 là organic nếu thiếu attribution.

Khi báo cohort coverage, giải thích nó chỉ đại diện người dùng được phép và quan sát được. Có thể thiết kế metric enrolled activation riêng, nhưng không so trực tiếp tỷ lệ với cohort đủ consent ngay ngày đầu.

### 20.9. Store counts như tín hiệu đối chiếu, không phải tử số

Giả sử báo cáo minh họa:

| Source aggregate | Count synthetic | Observed SDK first opens | Không nên suy |
| --- | ---: | ---: | --- |
| Google Play downloads/installs theo định nghĩa giả | 1.450 | Android 1.200 | “250 users bỏ app” |
| App Store aggregate download metric theo định nghĩa giả | 950 | iOS 800 | “150 người chưa mở” |

Không tự lấy `1200/1450` và `800/950` rồi công bố hai “install-to-first-open rates” cùng chuẩn, vì **population và units không chứng minh khớp**. Lệch có thể do review period, reinstall/updates, không mở, consent, device restore, store eligibility hoặc ingestion; cần nguồn/bộ lọc hợp lệ mới phân tích được.

### 20.10. Release 4.2.1 làm tăng conversion hay instrumentation đã đổi?

Trong fixture, Android 4.2.1 có 42,50% so 4.2.0 30,00%. Trước khi nói “onboarding tốt lên”, kiểm:

1. `definition_version` và trigger Save **có giống nhau** ở 2 builds?
2. Version 4.2.1 có ghi event trước DB commit không?
3. Cohort từ channel nào và tỷ lệ unknown có đổi?
4. App crashed trước first-open ở build cũ gây selection bias không?
5. Users có thật sự mở tính năng và đủ 72h chưa?
6. Backend/feature flag/permission changes có trùng release không?
7. Có low-RAM/OS/version mix khác không?
8. Một số users first-open build420100 update 420101 mới activate, attribution được giữ đúng không?

Một quyết định có trách nhiệm là **“cần kiểm thêm”**, không tự gán +12,5 điểm phần trăm là tác động nhân quả.

### 20.11. Regression dữ liệu làm thay đổi quyết định phát hành

QA seed `36 records`, `9 staged original photos`, owner TECH-A, outbox `OP-OPS-042-1=PENDING`. Sau update 4.2.1, một thử nghiệm giả quan sát:

~~~text
expected records: 36
observed records: 36
expected staged originals before server ACK: 9
observed staged originals: 8
server ACK: NONE
analytics activation rate: 42.50% on one first-open build cohort
~~~

**Kết luận: NO GO** theo chính sách data integrity của case. Một ảnh original pending bị xóa trước ACK **không thể được bù** bằng activation conversion cao hơn; analytics có thể vẫn ghi thành công trong khi người dùng thực bị mất dữ liệu.

### 20.12. Khi sửa data bug

Ứng viên fix 4.2.2 (Android code420102, iOS build122) **chỉ là tên giả định**. Muốn đạt:

- Business old-data test **36/36 records, 9/9 originals trước ACK**.
- API/backend owner/tenant negative tests.
- Stable op ID and lost-ACK idempotency.
- Analytics first-open/activation marker không nhân đôi sau update.
- Không chuyển cohort cũ sang 4.2.2.
- Consent/attribution integrity bảo toàn.
- SDK/build/version identity khớp final signed artifacts.
- Release owner/QA/data/security xét nghiệm thu trên **build thực**, không phải trên source vừa merge.

Không ghi “4.2.2 fixed” vào dashboard nếu chưa có binary/test evidence và không có dữ liệu first-open/activation của bản mới.

### 20.13. Báo cáo kết luận case

~~~yaml
case_id: fieldops-acquisition-2026w49
cohort_unit: app_instance
event_maturity: "72h event-time plus 24h lateness policy"
android_first_open_instances: 1200
android_local_activation_instances: 410
ios_first_open_instances: 800
ios_local_activation_instances: 230
overall_local_activation_rate_pct: 32.0
server_confirmed_activation_rate_pct: null
store_install_to_first_open_rate_pct: null
cross_device_unique_human_count: null
attribution_join_quality: "synthetic_per_instance_fixture_only"
privacy_policy: "collection_when_permitted"
pending_originals_expected_before_ack: 9
pending_originals_observed_after_bad_update: 8
release_decision: "NO_GO_SYNTHETIC_DATA_REGRESSION"
~~~

**Null ở các metrics không được chứng minh là đúng hơn số 0 bịa đặt.** Dataset không có server-confirmed count, không có hợp pháp per-user cross-device join hay store download-to-open matched cohort. Không tự suy các con số đó từ 640 local activations.

## 21. Mười sáu tiêu chí nghiệm thu để dùng chỉ số tăng trưởng trong phát hành

### 21.1. Release gate gồm data measurement và product safety

| ID | Điều kiện bắt buộc | Bằng chứng tối thiểu |
| --- | --- | --- |
| GRW-01 | Có event dictionary cho install/store vs first-open vs activation | Approved names/triggers/owners |
| GRW-02 | Đơn vị app instance được định nghĩa, không gọi unique human | Identity/reinstall/restore contract |
| GRW-03 | Consent/ATT/privacy collection policy rõ và được kiểm | Opt-in/out/late-consent negative tests |
| GRW-04 | Android/iOS first-open trigger đúng interactive milestone | Android Activity + iOS Scene tests |
| GRW-05 | Local activation predicate sau durable valid job commit | Database/file/validation regression |
| GRW-06 | Local activation và server-confirmed sync là hai metrics | ACK/ledger tests và event schema |
| GRW-07 | Event-ID + semantic uniqueness và offline outbox idempotent | Retry/process-death/ACK loss evidence |
| GRW-08 | App version/build đúng platform, first-open/activation builds tách | Signed builds/metadata/warehouse |
| GRW-09 | Distribution source vs acquisition channel/quality tách | Taxonomy, provider and unknown mapping |
| GRW-10 | Attribution compliance, không fingerprint/không gán aggregate per instance | Provider review, ATT/privacy policy |
| GRW-11 | Window 72h, cohort UTC, maturity, clock skew/late arrival rõ | Metric SQL/tests/watermark |
| GRW-12 | Conversion SQL đếm unique eligible instances, không trộn units | Reconciliation 1.200/410 + 800/230 |
| GRW-13 | Dashboards có nguồn, raw counts, attribution quality, freshness | As-of/definition version/source refs |
| GRW-14 | Test/debug data bị tách khỏi production, schema/privacy validation PASS | Ingest env/rate-limit/sanitization tests |
| GRW-15 | Business data/tenant authz/old-client upgrade không regress | 36 records/9 originals + negative tests |
| GRW-16 | Data/product/mobile/marketing/privacy owners phê duyệt GO/NO GO | Decision/audit/fix rollback plan |

**Không dùng 16/16 là đủ khi dữ liệu đo chưa được phép thu**: từng gate cần evidence tương ứng. Một gate BLOCKED/NOT_RUN không tự chuyển PASS nhờ tính theo % tổng; các trường hợp P0 mất dữ liệu hoặc privacy breach đều **NO GO** theo chính sách case.

### 21.2. Các mức quyết định

| Kết luận | Điều kiện | Hành động |
| --- | --- | --- |
| **GO** | Measurement contract + privacy + business/data tests đủ PASS | Phát hành/tiếp tục monitor |
| **CONDITIONAL GO** | Mandatory PASS, còn risk noncritical có owner/review date | Controlled rollout/report caveats |
| **NO GO** | Mất ảnh pending, sai authorization, theo dõi trái policy | Stop/incident/fix, không tối ưu metric thay |
| **BLOCKED** | Thiếu consent/spec/portal/source hoặc required test evidence | Thu bằng chứng, không công bố chỉ số |
| **HOLD/PAUSE** | Bản đã live có regression/unknown mandatory metrics | Containment, recheck build, fix |

**Dấu hiệu tăng growth không thay điều kiện an toàn**. Nếu một SDK update làm app lưu chậm hoặc hoạt động sai, số event nhiều hơn không đủ để ký release.

### 21.3. Một decision record trung thực

~~~text
Release: FieldOps Mobile 4.2.1 (Android 420101 / iOS 121)
Metric: activation_local_72h_rate / definition activation-local-v1
Cohort: 2026-12-01T00:00:00Z to 2026-12-08T00:00:00Z exclusive
Unit: analytics-eligible observed app instances
Android: 410 / 1200 = 34.17%
iOS: 230 / 800 = 28.75%
All: 640 / 2000 = 32.00%
Attribution note: per-instance channel only in synthetic fixture
Store-to-open conversion: NOT_ESTABLISHED
Server-sync-confirmed conversion: NOT_MEASURED
Data integrity: 8 / 9 pending originals before ACK (FAIL)
Decision: NO GO, independent of activation rate
Next: durable staging fix, signed new candidate, retest
~~~

Đây là **mẫu quyết định với dữ liệu giả**, không là bản ghi phát hành được phê duyệt. Với hệ thống thật phải có artifact hashes, testers/OS evidence, source definitions, quyền access và người ký.

### 21.4. Khi nào KPI có thể bắt đầu được công bố?

- Cohort đã trưởng thành và có event-time/received-time policy.
- Identity, consent và test traffic exclusions đã được QA.
- Attribution known/unknown share rõ; iOS aggregate-only không bị join giả.
- Không có schema/SDK regression làm mất nhiều events.
- Counts từ warehouse/SDK được đối soát qua test fixtures.
- Bản báo cáo ghi đúng unit; “2.000 app instances”, **không** “2.000 khách mới”.
- Có version/timestamp của metric calculation và owner.

Nếu thiếu điều kiện, báo **preliminary/blocked/coverage-limited**, không công bố số có hai chữ số thập phân như chân lý.

## 22. Bài tập độc lập: RouteLog Mobile và cohort activation 48 giờ

### 22.1. Mô tả sản phẩm

**RouteLog Mobile** hỗ trợ nhân viên giao hàng tạo hành trình, đánh dấu điểm dừng, chụp ảnh chứng từ giả lập và lưu offline khi không có mạng. Product muốn biết bao nhiêu **app instances quan sát first open** hoàn thành **hành trình hợp lệ đầu tiên được lưu bền trong 48 giờ**.

Đây là một bài **tách biệt FieldOps**: app ID, build, users, event definition, window, records và ngày khác nhau. Không cộng dữ liệu hoặc dùng các ID `JOB-OPS-042`/`OP-OPS-042-1` trong bài này.

### 22.2. Các giả định đã chốt

| Trường | Giá trị synthetic | Vai trò |
| --- | --- | --- |
| Run | `routelog-acquisition-2026w50` | Fixture riêng |
| Cohort | **08/12–14/12/2026 UTC** | [08/12 00:00, 15/12 00:00) |
| Window | **48 giờ** tính từ first-open | Upper bound exclusive |
| Data lateness grace | **24 giờ** | Chốt không sớm hơn **18/12 00:00 UTC** |
| Android app ID | `org.example.routelog` | Minh họa |
| iOS Bundle ID | `org.example.routelog` | Minh họa |
| Android first-open builds | `5.0.0 (500001)`, `5.0.1 (500002)` | Build semantics Android |
| iOS first-open builds | `5.0.0 (200)`, `5.0.1 (201)` | Build semantics iOS |
| Android first opens | **600** | Instance denominator |
| Android activated ≤48h | **240** | Local durable first route |
| iOS first opens | **400** | Instance denominator |
| iOS activated ≤48h | **100** | Local durable first route |
| Store Android aggregate | **780** | Khác source, không matched |
| Store iOS aggregate | **510** | Khác source, không matched |
| Local QA records | **25 hành trình** | Before/after test |
| Pending original images | **6** | Bền đến server ACK |
| Route | `ROUTE-050`, revision `2` | Business object |
| Operation ID | `OP-ROUTE-050-1` | Idempotent backend |
| Owner | `DRIVER-C / REGION-WEST` | Authz |
| Other account | `DRIVER-D / REGION-EAST` | Negative test |

“Được kích hoạt” ở đây là **tạo hành trình hợp lệ và commit local durable**, không phải mở bản đồ, nhấn nút Save, đăng nhập hoặc nhận server ACK. Những số liệu đều là **bài tập synthetic**, không là báo cáo Play/App Store.

### 22.3. Bảng theo acquisition channel

| Platform | Acquisition channel trong fixture | First opens | Activated ≤48h |
| --- | --- | ---: | ---: |
| Android | Paid | 200 | 70 |
| Android | Organic | 300 | 150 |
| Android | Unknown | 100 | 20 |
| **Android tổng** | | **600** | **240** |
| iOS | Paid | 100 | 25 |
| iOS | Organic | 150 | 60 |
| iOS | Unknown | 150 | 15 |
| **iOS tổng** | | **400** | **100** |

Giả định paid/organic attribution đủ điều kiện **trong fixture**. Khi dự án thật chỉ có Apple aggregate attribution, người học phải **không** tạo dữ liệu per-instance iOS từ số aggregate mà phải đổi report phù hợp.

### 22.4. Bảng theo first-open build

| Platform | First-open build | First opens | Activated ≤48h |
| --- | --- | ---: | ---: |
| Android | 5.0.0 / code500001 | 350 | 110 |
| Android | 5.0.1 / code500002 | 250 | 130 |
| **Android tổng** | | **600** | **240** |
| iOS | 5.0.0 / build200 | 250 | 45 |
| iOS | 5.0.1 / build201 | 150 | 55 |
| **iOS tổng** | | **400** | **100** |

Hai bảng theo channel và build đều cộng đúng totals, nhưng **không có giao channel×build**. Không được suy N paid activations trên build500002 khi chưa có cross-tab hợp lệ.

### 22.5. Nhiệm vụ A — viết event contract

1. Viết định nghĩa `first_open_observed` cho Android/iOS: interactive milestone, instance identity và consent eligibility.
2. Định nghĩa `route_saved_local_qualified` với validation, owner, record ID, persisted photo/route, transaction commit.
3. Tách `route_synced_confirmed` sau backend ACK thành event khác.
4. Nêu `schema_version` và `definition_version=activation-route-local-v1`.
5. Định nghĩa `session_started` và chỉ ra vì sao nó không thuộc denominator.
6. Định nghĩa `app_version_changed` không reset first-open.
7. Thiết kế `event_id`, `app_instance_id`, `operation_id` có scope khác nhau.
8. Liệt kê tối thiểu 6 properties **cần/được phép** và 6 properties **không được thu theo mặc định**.

### 22.6. Nhiệm vụ B — tính tỷ lệ

1. Tính Android và iOS local activation 48h, tổng app instances.
2. Tính paid, organic, unknown trên từng platform.
3. Tính paid, organic, unknown trên hai platform cộng gộp, nói rõ **weighted by instances**.
4. Tính conversion theo **first-open build** cho Android/iOS.
5. Tính chênh lệch điểm phần trăm giữa Android code500002 và 500001.
6. Giải thích vì sao `780−600=180` không chứng minh 180 người bỏ app.
7. Giải thích vì sao `510−400=110` không phải số iOS opt-out.
8. Nếu SDK báo 520 sessions Android ngày đầu, có thể dùng 520 làm denominator cho 240 activated instances không?
9. Nếu user first-open vào cuối 14/12, khi nào cohort mới đủ 48h +24h?
10. Nếu activation đúng T+48h, xử lý thế nào với upper bound exclusive?

### 22.7. Nhiệm vụ C — bốn ca identity/consent

| Mã | Tình huống | Yêu cầu |
| --- | --- | --- |
| `RL-C01` | User mở Android sau install nhưng chưa consent analytics | Không gửi optional first-open |
| `RL-C02` | Hai ngày sau mới cho phép collection | Dùng enrolled observation, không backfill |
| `RL-C03` | User gỡ/cài lại RouteLog | Định nghĩa instance mới theo policy, không gọi human mới |
| `RL-C04` | User C trên Android, cùng account đăng nhập iPhone | Không cross-device merge nếu chưa có quyền và metric riêng |

Với mỗi ca, viết **state before/after**, event nào được hoặc không được gửi, quyền liên quan và ảnh hưởng tới denominator.

### 22.8. Nhiệm vụ D — data integrity và backend

Trước update từ 5.0.0→5.0.1:

~~~text
local_records = 25
pending_original_images = 6
route = ROUTE-050, revision=2
operation = OP-ROUTE-050-1, state=PENDING
owner = DRIVER-C / REGION-WEST
network = OFFLINE
canonical_server_ACK = NONE
~~~

Thiết kế tối thiểu:

1. Over-install Android/iOS qua đường hợp lệ giữ app identity.
2. DB migration/scene/activity relaunch vẫn còn **25/25 records**.
3. Trước ACK còn **6/6 original images**.
4. HTTP 503/network offline → retry cùng operation ID.
5. Server commit thành công nhưng response ACK mất → replay idempotent.
6. Client analytics ACK bị mất → replay **event ID** riêng, không gửi hai activations.
7. C logout/D login → D không xem/đồng bộ C data.
8. Tắt analytics optional → business routes vẫn được lưu.

**Nếu còn 5/6 images trước ACK thì release NO GO**, không vì dashboard activation tốt mà chấp nhận mất chứng từ.

### 22.9. Nhiệm vụ E — SQL, data quality và dashboard

- Viết SQL nhóm first-open theo **platform + app instance**, upper bound [T, T+48h).
- Chỉ lấy cohort đã qua **48h window +24h late grace**.
- Có `event_name/definition_version/environment` filters.
- Dedup retry cùng `event_id` và semantic instance+definition.
- Chặn activation không có first-open eligible hoặc sai time quality.
- Có cột `acquisition_channel` và attribution provenance.
- Không tự join Apple aggregate attribution vào per-instance table.
- Dashboard hiển thị số đếm và %, last-refreshed-as-of, missing consent/unknown channel, app builds.

### 22.10. Đáp án số học để tự đối chiếu

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| Android activation 48h | 240/600×100% | **40,00%** |
| iOS activation 48h | 100/400×100% | **25,00%** |
| Tổng app instances | 340/1.000×100% | **34,00%** |
| Android paid | 70/200×100% | **35,00%** |
| Android organic | 150/300×100% | **50,00%** |
| Android unknown | 20/100×100% | **20,00%** |
| iOS paid | 25/100×100% | **25,00%** |
| iOS organic | 60/150×100% | **40,00%** |
| iOS unknown | 15/150×100% | **10,00%** |
| Combined paid | 95/300×100% | **≈31,67%** |
| Combined organic | 210/450×100% | **≈46,67%** |
| Combined unknown | 35/250×100% | **14,00%** |
| Android code500001 | 110/350×100% | **≈31,43%** |
| Android code500002 | 130/250×100% | **52,00%** |
| Android new−old build | 52−31,42857… | **≈20,57 điểm phần trăm** |
| iOS build200 | 45/250×100% | **18,00%** |
| iOS build201 | 55/150×100% | **≈36,67%** |
| Pending originals 5/6 | 5/6×100% | **≈83,33%; FAIL** |

Các giá trị làm tròn chỉ giúp trình bày, không chứng minh biến động do app build. Cần kiểm channel/device/consent/time differences. Hai report theo build và channel **không đủ cross-tab** nên không được “bù bằng” một phép nhân giả.

### 22.11. Hai quyết định đúng theo case

**Bản 5.0.1 chưa public, kiểm thử thấy 5/6 pending originals:** **NO GO**. Sửa durable staging/cleanup, retest 6/6, owner/tenant và idempotent upload, đồng thời kiểm activation trigger sau local commit.

**Bản 5.0.1 đã public và users báo mất original:** kích hoạt **incident/containment**, tạm ngừng mở rộng khi có thể, tránh yêu cầu gỡ app, bảo vệ API cũ và chuẩn bị **roll-forward** trên Android/iOS theo kênh phát hành. Không giả một backend analytics fix tự khôi phục ảnh đã bị xóa.

### 22.12. Hai mươi câu hỏi tự kiểm tra

1. Store install/download và first open khác gì?
2. Một first-open app instance có chắc là một người mới không?
3. Vì sao `onResume` hoặc `scenePhase.active` không là trigger first open?
4. Vì sao phải phân biệt `acquisition_channel` và `distribution_source`?
5. Khi nào channel nên là unknown?
6. Cơ chế nào ngăn event retry bị đếm đôi?
7. Semantic dedup khác event-ID dedup ra sao?
8. Vì sao không backfill first-open trước consent theo policy này?
9. iOS aggregate attribution có join được mọi app instance không?
10. ATT ảnh hưởng quyết định tracking ở điểm nào?
11. UTC event time khác server received time vì sao?
12. Cohort 14/12 cuối ngày đủ 48h+24h vào mốc nào?
13. Activation đúng T+48h có được tính không?
14. Khi Android build đổi trước activation, gán cohort build nào?
15. 240 activations/600 first opens có bằng 240/520 sessions không?
16. Vì sao 780–600 không là 180 abandoners?
17. Local activation và server ACK khác nhau thế nào?
18. Nếu thiếu ảnh original trước ACK, release decision đúng là gì?
19. Vì sao 52% vs 31,43% không tự chứng minh build mới gây tăng trưởng?
20. Một dashboard chỉ hiển thị phần trăm thiếu raw counts/as-of dễ gây sai như thế nào?

### 22.13. Sản phẩm bài tập cần nộp

Nộp **event dictionary**, **consent/identity state machine**, **source/channel map**, **SQL cohort 48h**, **metric sheet có raw counts**, **ít nhất 20 test cases có expected/actual**, **runbook 3 lỗi dữ liệu chất lượng** và **GO/NO GO memo** có chủ sở hữu. Không tạo event logs hoặc store screenshots giả thành bằng chứng production.

## 23. Runbook: điều tra sai lệch install, first open, activation và channel

### 23.1. Triage mặc định khi một biểu đồ tăng/giảm bất thường

Trước khi tìm root cause, cố định:

~~~text
incident_id
metric_name and definition_version
event_schema_version
app_id + platform + distribution/environment
first_open_build and activation_build if applicable
UTC cohort interval and maturity/watermark
source and numerator/denominator units
known consent/attribution exclusions
release/SDK/backend/feature-flag changes
source event samples only from permitted synthetic data
owner and next verification evidence
~~~

Không so `activation_local_72h_rate` Android đang mature với iOS cohort vừa mở được 12 giờ, hoặc gộp Google Play installs với SDK first opens. Câu hỏi đầu tiên luôn là **“Hai số này có cùng ý nghĩa không?”**

### 23.2. Runbook A — store installs tăng nhưng first opens không tăng

1. Xác nhận **tên metric store**, account/territory, platform, kỳ đo và đơn vị.
2. Kiểm dữ liệu store có download/reinstall/update/first-time unit differences không.
3. Kiểm app code/SDK init, splash crashes và first interactive milestone.
4. Kiểm consent collection coverage và người chưa mở app.
5. Kiểm outbox pending/ingest lag và environment/build filters.
6. Kiểm attribution/provider data freshness.
7. Nếu không có linkage được phép, báo **“không xác định nguyên nhân chính xác”**, không gán toàn bộ chênh lệch cho churn hoặc opt-out.

**Không tính** số người “cài rồi bỏ” bằng `store_install_count−sdk_first_opens` khi population khác.

### 23.3. Runbook B — first opens tăng gấp đôi sau update 4.2.1

1. Kiểm Android `Activity.onCreate/onResume`, iOS `scenePhase.active` có bị gắn first-open nhiều lần không.
2. Kiểm marker outbox/instance ID có được giữ sau app update không.
3. Kiểm backup/restore và local schema migration.
4. Query `COUNT(DISTINCT app_instance_id)` vs raw events, kiểm semantic duplicates.
5. Kiểm `event_id` có được tạo mới mỗi retry không.
6. Kiểm SDK tự động phát một `first_open` khác với custom event không.
7. Sửa trigger/transaction/ingest, viết regression và versioned metric restatement.

Không “sửa dashboard” bằng cách chia đôi số first opens; một số app instances có thể lặp 3–4 lần và những users khác không lặp.

### 23.4. Runbook C — activation tăng nhưng biên bản lưu thất bại

Kiểm:

- Event có được phát **trước** validation/local commit không?
- Có thể UI hiển thị Success khi DB rollback không?
- Ảnh original còn bền, record mở lại sau process death không?
- Analytics SDK có được gọi trước khi business transaction hoàn tất không?
- Có retry tạo nhiều `activation_qualified` events không?
- Schema/definition version có bị đổi từ “save committed” sang “button clicked” không?
- Business outbox/ACK có bị nhầm với analytics outbox không?

Nếu dữ liệu người dùng mất, **dừng phát hành/incident theo severity**. Đừng giữ activation rate cao bằng cách nuốt lỗi save; sửa business invariant và restate metrics nếu cần.

### 23.5. Runbook D — iOS paid campaign “mất” hết attribution

1. Xác nhận có phải **Apple aggregate-only attribution** không.
2. Kiểm ATT/privacy/consent changes và SDK/provider supported APIs.
3. Kiểm attribution windows, postback delays, thresholds và provider mapping khi có dữ liệu chính thức.
4. Kiểm launch/release timing, app ID/storefront/config.
5. Không tự join aggregate postbacks vào app_instance_id.
6. Không fingerprint hoặc dùng email/device fingerprints để “bù”.
7. Báo unknown/unattributed share và aggregate marketing results riêng, kèm giới hạn.

Không giả “mọi iOS paid installs phải có campaign_key trong first_open”. Chính sách bảo vệ riêng tư có thể cố ý giới hạn per-user attribution.

### 23.6. Runbook E — Android Play Install Referrer trống

1. Kiểm đường cài thực có **đến từ Play** không.
2. Kiểm plugin/SDK/Install Referrer API setup phù hợp.
3. Kiểm thiết bị/Play service availability và timeouts.
4. Kiểm có ghi nhầm “request failed” thành organic không.
5. Kiểm parse/campaign allowlist; không log raw referrer.
6. Kiểm test build/internal/enterprise distributions.
7. Nếu không có evidence, để `unattributed/unknown` và ghi coverage.

Referrer có mặt không chứng minh click quảng cáo trung thực hoặc first-open conversion; cần quy trình attribution/anti-fraud phù hợp.

### 23.7. Runbook F — người dùng mở app trước khi chấp thuận analytics

1. Kiểm product privacy collection policy/ATT khi áp dụng.
2. Nếu first open xảy ra khi collection không được phép, **không gửi** event đó.
3. Khi collection được phép sau, dùng `analytics_first_observed_open` với mốc **lần observation thực**, không backfill ngầm.
4. Đánh dấu cohort scope rõ; không nhập nhằng với true-first-open.
5. Dùng store aggregates riêng theo metric source, không ghép từ chênh lệch.
6. Kiểm consent revoke xóa/purge queued telemetry mà không ảnh hưởng business data.

Không xem người chưa cho phép analytics là **người thất bại activation**; họ nằm ngoài cohort được quan sát theo định nghĩa này.

### 23.8. Runbook G — conversion theo event-time lệch với received-time

1. Kiểm `occurred_at_utc` có timezone/offset hợp lệ không.
2. Kiểm app offline và outbox backlog.
3. Kiểm `received_at_utc` là server timestamp, không phải timestamp của source UI.
4. Kiểm clock skew/out-of-order milestones.
5. Tách dữ liệu preliminary và finalized theo watermark.
6. Reconcile late events và công bố report revision.
7. Không tự đổi toàn bộ occurred times thành received time để tăng/giảm conversion.

Ví dụ first open 02/12 08:00, activation 03/12 10:00 nhưng ingest 06/12: event thuộc 72h theo event-time nếu timestamp quality hợp lệ, dù received sau 72h.

### 23.9. Runbook H — cohort cuối tuần có tỷ lệ thấp bất thường

Xác nhận **cohort maturity**: một first open cuối 07/12 có đủ 72h chỉ gần cuối 10/12; với grace 24h trong ví dụ, không nên chốt trước 12/12 UTC. Dùng một tile “preliminary 24h observed” riêng nếu phải xem sớm. **Không** lấy cohort chưa mature so với 72h conversion finalized để kết luận app release có regression.

### 23.10. Runbook I — activation event được backend nhận trước first open

Điều tra:

- Client outbox ưu tiên/retry khác nhau.
- First-open bị bỏ vì consent/atomicity bug.
- Clock skew event-time.
- App instance ID bị reset giữa events.
- Server dedup/ingestion order.

Nếu xảy ra do delivery order, warehouse nên reconcile event-time sau khi first-open tới. Nếu không có eligible first-open, activation là **orphan**, không ép vào denominator hoặc tạo first-open giả. Ghi orphan metrics và fix instrumentation.

### 23.11. Runbook J — conversion giảm sau phiên bản ứng dụng mới

1. Kiểm `first_open_build` vs `activation_build`.
2. Kiểm activation predicate/definition unchanged across builds.
3. Kiểm permission, onboarding, DB save, offline defects.
4. Kiểm crash/fatal trước interactive milestone hoặc commit.
5. Kiểm channel/OS/device/consent composition.
6. Kiểm cohort đã mature và data freshness.
7. Lập device-specific regression tests, không đổ hết cho marketing.
8. Nếu có data loss/authorization issue, **NO GO/incident** theo policy.

Một số giảm có thể do telemetry không gửi, không nhất thiết product value giảm. Ngược lại, không phải telemetry xanh là UX tốt.

### 23.12. Runbook K — report paid, organic và unknown không cộng khớp tổng

Các nguyên nhân có thể:

- Một instance được gán **nhiều channel mappings** thay vì một snapshot as-of.
- Attribution late-arrival đổi historical rows.
- Channel `null` bị exclude khi group SQL.
- Aggregate-only data được cộng lẫn per-instance data.
- Một người dùng đa thiết bị bị dedup không nhất quán.
- Tập consent/exclusion khác giữa metrics.

Để sửa, chốt **một channel snapshot per eligible instance** với mapping version/as-of; `unknown` là nhóm có giá trị, không loại bỏ. So:

~~~text
SUM(first_open_instances_by_channel) == total_eligible_instances
SUM(activated_instances_by_channel) == total_activated_instances
activated_by_channel <= first_open_by_channel
~~~

Những invariants này áp dụng **khi mọi instance được gán đúng một channel bucket trong cùng report**, không áp cho các nguồn aggregate không join được.

### 23.13. Runbook L — một tester dùng cả Android và iOS

Nếu dashboard bị hỏi “có bao nhiêu người thực?”:

1. Nêu metric hiện tại là **app instances**.
2. Kiểm sản phẩm có quyền/nền tảng định danh authenticated user không.
3. Nếu muốn user-level conversion, tạo spec riêng, cohort logic và cross-device dedup policy.
4. Không tự merge bằng advertising ID/Keychain/device fingerprint.
5. Xử lý shared device, account merge, logout/login và privacy deletion.
6. Báo source bias: cross-device unique human count **UNKNOWN** nếu thiếu dữ liệu hợp lệ.

Đừng đổi nhãn 2.000 app instances thành “2.000 khách mới” vì quản lý muốn một KPI dễ hiểu.

### 23.14. Runbook M — privacy incident trong analytics payload

Nếu phát hiện token/PII trong events:

- Dừng nguồn phát/thu thập nguy hiểm khi có thể và theo incident policy.
- Giới hạn quyền và quarantine raw payload.
- Xác định SDK/providers, retention, transfers và đối tượng ảnh hưởng.
- Thực hiện remediation/deletion/notification theo pháp lý/policy.
- Sửa instrumentation thành allowlisted fields/safe error codes.
- Thêm negative privacy regression tests.
- Không copy raw payload vào issue/Slack/email rộng rãi.

**Không** chỉ đổi dashboard để ẩn PII trong khi server/SDK vẫn lưu nó.

### 23.15. Runbook N — event delivery tăng vọt do ACK loss

Kiểm:

- Client có giữ `event_id` qua retry không?
- Backend ACK gửi sau durable commit chưa?
- Duplicate same ID/same hash có được trả accepted không?
- Duplicate same ID/different payload có conflict/quarantine không?
- Semantic unique instance+definition có ngăn hai activation IDs không?
- Outbox backoff có ngăn event storm/battery drain không?
- Business upload queue có bị ảnh hưởng không?

Một event được gửi 100 lần **không** được đếm 100 activation. Data quality report vẫn có thể ghi `delivery_attempts=100` trong internal diagnostics phù hợp.

### 23.16. Runbook O — đội thay “activation” từ save local sang sync server

Đây là thay đổi **ý nghĩa KPI**, không phải bug SQL đơn giản:

1. Đóng dấu definition cũ `activation-local-v1`.
2. Định nghĩa mới `activation-server-v1`, ACK/owner/operation predicate.
3. Chọn window 72h/7d phù hợp giá trị sản phẩm và đăng rõ.
4. Đánh giá có dữ liệu lịch sử đủ quyền để backfill chính xác hay không.
5. Giữ hai series tách biệt; nếu restate, ghi revision/change log.
6. Đào tạo stakeholders không so hai tỷ lệ khác nghĩa như cùng một phép đo.
7. QA Android/iOS/backend/warehouse đồng bộ definition version.

**Đừng** hiển thị một đường liên tục ghi “activation 35% → 21%” khi ngày giữa kỳ đội vừa đổi tiêu chí từ local save sang server ACK mà không chú giải.

## 24. Checklist giao vận, tài liệu tham khảo và kết luận

### 24.1. Checklist sản phẩm và từ điển sự kiện

- [ ] Có một câu mô tả **giá trị đầu tiên người dùng nhận** cho mỗi product flow.
- [ ] Store install/download, first-open observed, sign-in, onboarding và activation được **định nghĩa khác nhau**.
- [ ] Metric có `metric_name`, owner, `definition_version`, unit và chính sách eligibility.
- [ ] `first_open_observed` phát tại điểm trải nghiệm **có thể tương tác**, không từ mỗi lifecycle callback.
- [ ] `activation_qualified` chỉ phát **sau durable valid business commit**, không từ click Save.
- [ ] Local activation và server-confirmed ACK là **hai metrics**.
- [ ] Từng event có `event_name, schema_version, definition_version, event_id, occurred_at_utc`.
- [ ] Properties không chứa raw business content/token/PII.
- [ ] Event names/platform/build/channel enums được chuẩn hóa giữa Android/iOS.
- [ ] SDK auto-collected events được đối chiếu với custom taxonomy, không đếm đôi.
- [ ] Khi đổi business predicate, tạo definition version mới và ghi change log.
- [ ] Có event owner, QA oracle, retention và deprecation policy.

### 24.2. Checklist app identity, version và instance lifecycle

- [ ] Android `applicationId/versionName/versionCode` đúng release variant.
- [ ] iOS `CFBundleIdentifier/CFBundleShortVersionString/CFBundleVersion` đúng archive.
- [ ] Không trộn Android versionCode với iOS build number mà thiếu platform.
- [ ] Có `app_instance_id` random/policy-scoped, không là advertising ID/device serial.
- [ ] Marker/instance ID sống qua process death/app update đúng semantics.
- [ ] Uninstall/reinstall, Android backup và iOS backup/Keychain được test theo policy.
- [ ] `first_open_build` không đổi khi app update trước activation.
- [ ] `activation_build` ghi đúng build tại milestone.
- [ ] Account switch không gán hoạt động A sang B.
- [ ] Cross-device identity không tự merge nếu không có quyền/metric user-level.
- [ ] Test/debug/TestFlight/enterprise instances được tách khỏi production.
- [ ] App version đổi không làm mới activation milestone trên cùng instance.

### 24.3. Checklist acquisition attribution, consent và privacy

- [ ] `distribution_source` và `acquisition_channel` là **hai trường**.
- [ ] `unknown/unattributed` không bị tự gán thành organic.
- [ ] Paid/campaign chỉ được gán theo evidence/mapping được phép, không raw URL.
- [ ] Play Install Referrer chỉ dùng khi distribution/API/permissions hỗ trợ.
- [ ] iOS attribution aggregate-only không bị join giả vào từng instance.
- [ ] ATT/IDFA/tracking và SDK collection tuân các chính sách đang áp dụng.
- [ ] **Không** fingerprint để bù quyền tracking bị từ chối.
- [ ] Deferred consent tạo observation hợp nghĩa, không backfill ngầm trước consent.
- [ ] Consent revoke ngừng gửi optional queued analytics theo retention/deletion policy.
- [ ] Event payload không chứa email, tên khách, token, OTP, GPS, ảnh gốc/EXIF hoặc raw requests.
- [ ] Hash user ID không được mặc định là dữ liệu vô danh tuyệt đối.
- [ ] Có RBAC, vendor review, data retention, audit và handling deletion request phù hợp.
- [ ] Không loại unknown attribution khỏi mẫu số để làm conversion cao hơn.
- [ ] Marketing hiểu những giới hạn data availability do privacy-preserving attribution.

### 24.4. Checklist thời gian, gửi offline và dedup

- [ ] `occurred_at_utc` khác `received_at_utc`; dữ liệu offline không bị gán sai thời gian.
- [ ] Cohort UTC là khoảng nửa mở có start/end rõ.
- [ ] Activation window **[T, T+72h)** theo metric FieldOps; bài RouteLog dùng riêng **48h**.
- [ ] Có maturity/watermark và data-lateness handling.
- [ ] Clock skew, timestamp quá tương lai và activation-before-open có quarantine policy.
- [ ] Out-of-order events được reconcile theo event time khi đủ điều kiện.
- [ ] Outbox event được tạo bền với `event_id` cố định trước retry.
- [ ] Backend chỉ ACK sau durable ingest; duplicate same ID/cùng payload không tạo event mới.
- [ ] Semantic uniqueness chặn nhiều first-open/activation trên cùng instance/definition.
- [ ] Raw schema invalid/conflicting payloads được reject/quarantine theo policy.
- [ ] Data quality monitors đo duplicate, orphan, missing build, channel unknown và ingest lag.
- [ ] Analytics outbox không chặn foreground UX/Save business data.
- [ ] Khi network/SDK lỗi, không xóa business outbox hay ảnh chưa ACK.
- [ ] Báo cáo late correction và as-of revision nếu event đến sau grace.

### 24.5. Checklist conversion SQL và dashboard

- [ ] Denominator là **eligible first-open app instances**, không phải sessions hay store installs.
- [ ] Numerator là **instances có ít nhất một activation_qualified** trong window.
- [ ] Không đếm nhiều save events/retry events thành nhiều converted instances.
- [ ] Khi denominator=0, rate là **no data/undefined**, không phải 0%.
- [ ] SQL dùng `event_name, schema/definition, environment, time_quality` filters đúng.
- [ ] SQL join cùng `app_id/platform/app_instance_id`, không join chỉ theo build.
- [ ] Attribution channel snapshot/as-of có version/audit.
- [ ] Channel/first-open build/country/OS segment đủ số mẫu và privacy review.
- [ ] Unknown channel được giữ trong sums, không discard.
- [ ] Có consistency checks: totals theo channel và build bằng tổng cohort khi nhóm phủ hết.
- [ ] Dashboard trình bày **raw counts + % + date UTC + as-of + metric version**.
- [ ] First-open và activation builds tách riêng để đánh giá update.
- [ ] Không tạo giả cross-tab từ hai bảng marginal.
- [ ] Store reports và per-instance funnel nằm trong hai ô/nguồn riêng.
- [ ] So sánh releases xét channel mix, consent, OS/device và confidence/sampling.
- [ ] Dashboard không tuyên bố causal uplift nếu không có experiment/adjustment đủ điều kiện.

### 24.6. Checklist business/data/release integrity

- [ ] Android Room và iOS storage commit cùng business predicate trước activation.
- [ ] Không ghi activation khi Save validation/DB transaction fail.
- [ ] Staged original files bền trước canonical server ACK.
- [ ] HTTP 503/timeout/lost ACK không gây duplicate business effects.
- [ ] Business `operation_id` khác Analytics `event_id`.
- [ ] A logout/B login không gửi A data bằng B token hoặc hiển thị A record.
- [ ] Backend object/tenant authorization độc lập client analytics metadata.
- [ ] App update không làm đổi nguồn first-open/build lịch sử.
- [ ] SDK analytics failure không làm app mất biên bản.
- [ ] Privacy withdrawal không xóa business-owned pending files.
- [ ] Old-client/backend compatibility được test khi release.
- [ ] Synthetic fixture **36/36 records, 9/9 originals** còn trước ACK trong FieldOps.
- [ ] Nếu chỉ còn 8/9 originals hoặc lộ quyền tenant, **NO GO/incident** theo policy.
- [ ] Test data không được đưa vào production cohort.

### 24.7. Checklist ký nhận và bàn giao

- [ ] `GAT-01..GAT-64` có expected/observed/status/evidence, không tự tô PASS.
- [ ] `GRW-01..GRW-16` có chủ sở hữu và review.
- [ ] Product phê duyệt activation predicate theo giá trị người dùng.
- [ ] Android/iOS leads phê duyệt lifecycle/build/consent instrumentation.
- [ ] Backend phê duyệt ingest idempotency và server ACK semantics.
- [ ] Data team phê duyệt metric SQL, version, maturity, restatement và monitoring.
- [ ] Marketing/growth hiểu attribution scope và unknown share.
- [ ] Security/privacy kiểm data minimization, tracking policies và vendor access.
- [ ] QA chứng minh business data/tenant invariants trên đúng build.
- [ ] Release owner đánh giá GO/NO GO và observability sau khi phát.
- [ ] Có runbook khi conversion thay đổi do instrumentation, not product.
- [ ] Nếu một gate bắt buộc BLOCKED, report giữ **UNKNOWN**, không suy thành PASS.

### 24.8. Bảng chẩn đoán nhanh

| Biểu hiện | Bước đầu tiên |
| --- | --- |
| Store downloads nhiều hơn SDK first opens | So definitions/coverage, không lấy hiệu thành abandoners |
| First opens nhân đôi sau update | Kiểm durable marker/lifecycle/SDK auto events |
| Activation đẹp lên sau SDK update | Kiểm predicate sau commit và definition version |
| Unknown channel tăng trên iOS | Xem attribution aggregate/privacy/consent; không fingerprint |
| Play Referrer vắng | Kiểm distribution path/API, dùng unknown |
| Offline activation tới backend muộn | So occurred/received, watermark |
| Activation nằm trước first open | Clock/identity/delivery reconciliation |
| Bảng channel không cộng khớp | Kiểm mapping snapshot/null/duplicates |
| Build mới có conversion khác | Kiểm cohort mix/consent/build attribution |
| App update được tính là fresh install | Kiểm ID persistence/backup/version change |
| Người đã từ chối analytics vẫn bị ghi event | Ngừng collection và privacy incident handling |
| Một activation phát nhiều event_id | Semantic unique + client transaction fix |
| Dashboard gọi 2.000 instances là 2.000 people | Sửa metric unit, không deanonymize |
| Dữ liệu record/ảnh mất trước ACK | **NO GO**, sửa business data, không tối ưu event count |
| Chưa đủ thời gian 72h | Preliminary hoặc chờ cohort mature |

### 24.9. Tài liệu tham khảo chính thức

Để triển khai trên phiên bản SDK/OS/store thực tế, kiểm lại tài liệu **chính thức** trước khi chọn API, consent, dữ liệu attribution hoặc định nghĩa report. Các liên kết dưới đây là **điểm bắt đầu tra cứu**, không phải xác nhận online về phiên bản/quy định mới nhất:

- [Android Developers — App startup](https://developer.android.com/topic/performance/vitals/launch-time) — điểm đầu tương tác và startup instrumentation.
- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle) — không dùng lifecycle callback làm fresh install.
- [Android Developers — Room persistence](https://developer.android.com/training/data-storage/room) — transaction/durable local state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — retry/constraints cho background work.
- [Android Developers — Android App Bundle/versioning](https://developer.android.com/studio/publish/versioning) — versionName/versionCode.
- [Google Play — Install Referrer](https://developer.android.com/google/play/installreferrer) — tham số nguồn Play khi phù hợp.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/) — định nghĩa metrics và policy theo tài khoản.
- [Firebase — Analytics events](https://firebase.google.com/docs/analytics/events) — danh mục SDK/auto collected events theo version.
- [Firebase — Log events](https://firebase.google.com/docs/analytics/events?platform=android) — trigger events và SDK options.
- [Firebase — Privacy and Security](https://firebase.google.com/support/privacy) — quyền riêng tư và dữ liệu SDK.
- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/) — App Analytics/first-time downloads và units.
- [Apple Developer — App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency) — tracking permissions khi áp dụng.
- [Apple Developer — SKAdNetwork](https://developer.apple.com/documentation/storekit/skadnetwork) — ad attribution theo chính sách.
- [Apple Developer — AdAttributionKit](https://developer.apple.com/documentation/adattributionkit) — attribution APIs/phạm vi được hỗ trợ.
- [Apple Developer — User Privacy and Data Use](https://developer.apple.com/app-store/user-privacy-and-data-use/) — quy định về privacy/tracking.
- [Apple Developer — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/) — disclosure dữ liệu và SDKs.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata) — lưu trạng thái local với model phù hợp.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata) — dữ liệu bền và transactions.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — lifecycle/background scheduling.
- [Google Cloud — GoogleSQL query syntax](https://cloud.google.com/bigquery/docs/reference/standard-sql/query-syntax) — `QUALIFY`, `COUNTIF`, time filtering và dedup theo warehouse dialect.

**Cảnh báo áp dụng:** Không suy rằng Play Install Referrer, Firebase `first_open`, App Store first-time downloads, AdAttributionKit và ATT có cùng khả năng per-user linkage. Các product versions, limitations, API status/permission và dashboard definitions có thể thay đổi. Quy trình thật phải kiểm **đúng SDK/app version/cửa hàng/quốc gia, consent/ATT policy và nguồn số liệu có quyền truy cập**.

### 24.10. Mẫu metric contract dùng trong dự án thực

~~~yaml
metric_id: activation_local_72h_rate
metric_definition_version: activation-local-v1
population_unit: eligible_app_instance
denominator_event: first_open_observed
denominator_definition_version: first-open-v1
numerator_event: activation_qualified
numerator_definition_version: activation-local-v1
value_predicate: "first valid durable local job save"
cohort_timezone: UTC
cohort_interval: "[start_utc, end_utc)"
activation_window: "[first_open_at, first_open_at + 72 hours)"
allowed_lateness: "24 hours for this teaching example"
first_open_build: immutable_at_event
activation_build: as_observed_at_activation
channel: lawful_as_of_first_open_mapping_or_unknown
attribution_quality: explicit_provider_and_provenance
include_test_events: false
count_unique: app_instance_id
metric_as_of: "MUST_BE_CALCULATED"
privacy_eligibility: "APPROVED_POLICY_REQUIRED"
owner: "DATA_PRODUCT_MOBILE_RELEASE"
~~~

Đây là **template minh họa**, chưa có phê duyệt thật. Khi thay đổi tiêu chí activation/window/identity, phải tạo **metric definition version mới**, review dữ liệu lịch sử và báo rõ sự thay đổi với stakeholders.

### 24.11. Tóm tắt quy trình

~~~text
Define first user value and qualifying business state
  -> distinguish store installs vs first observed open
  -> choose app-instance and consent eligibility
  -> define exact 72h event-time conversion window
  -> normalize Android/iOS build + source + channel
  -> emit one event after valid durable business commit
  -> enqueue permitted analytics separately from business outbox
  -> retry same event_id; ingest + semantic dedup
  -> validate schema, privacy, event-time and attribution quality
  -> mature cohort, join first-open to qualified activation
  -> report raw counts, percent, source, definitions and freshness
  -> compare releases cautiously; keep data/security release gates
~~~

### 24.12. Kết luận

**Ghi nhớ:** Thiết kế sự kiện tăng trưởng di động bắt đầu từ **định nghĩa hành vi và đơn vị đo**, không phải việc thêm lệnh `logEvent` tùy tiện. Lượt tải/cài theo Google Play hoặc App Store **khác** lần đầu app được quan sát đang mở; người dùng cài lại hoặc dùng cả Android/iOS **khác** người duy nhất. Một kích hoạt có giá trị phải là **business milestone xác minh được**, như biên bản hợp lệ lưu bền khi offline, còn backend sync ACK là milestone khác. Mọi event phải gắn **thời gian xảy ra, app instance, Android/iOS build, kênh và attribution quality được phép, consent, schema/definition version**, được gửi lại bằng **cùng event ID** và dedup trên backend. Conversion chỉ đúng khi numerator/denominator có **cùng population**, cohort đã đủ cửa sổ 72h (hoặc 48h trong bài tập riêng) và dữ liệu đến muộn được xử lý minh bạch. Không suy unknown thành organic, không fingerprint để lách quyền riêng tư, không suy nhân quả từ hai tỷ lệ thô và **không đánh đổi dữ liệu người dùng để làm đẹp dashboard**. **Một hệ đo lường tốt giúp đội sản phẩm biết chính xác điều gì đã xảy ra, điều gì còn chưa thể quan sát và bước tiếp theo cần kiểm chứng.**
