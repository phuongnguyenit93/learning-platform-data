# Thu phản hồi người dùng và đối chiếu với dữ liệu kỹ thuật

> **Chương:** Giám sát sau phát hành  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, đánh giá vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và giải pháp đa nền tảng.  
> **Trọng tâm:** đưa tiếng nói người dùng vào quy trình vận hành **có kiểm chứng**, đối chiếu với dữ liệu kỹ thuật theo phiên bản, thiết bị, cửa sổ thời gian và quyền riêng tư; biến phát hiện thành quyết định ưu tiên, sửa lỗi, trả lời và theo dõi kết quả.  
> **Phạm vi thời gian:** tài liệu và ví dụ đối chiếu tới 15/12/2026. Mọi tên app, số người, phiên bản, tỷ lệ và trường hợp mang mã `PM-07` là **dữ liệu học tập giả định**, không phải dữ liệu thật của App Store, Google Play hay người dùng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định các kênh phản hồi khác nhau: Google Play reviews, App Store reviews, TestFlight, biểu mẫu trong app, email/support, khảo sát, CSAT, nhóm doanh nghiệp và phản hồi accessibility.
2. Phân biệt *rating*, *review*, *feedback submission*, *support case*, *complaint*, *affected device*, *crash event*, *user-perceived crash device-day*, *session*, *ANR*, *HTTP attempt* và *business operation*.
3. Thiết kế mẫu phản hồi tự nguyện có thông tin tái hiện hữu ích nhưng **không ép thu dữ liệu nhạy cảm**; giữ đường hỗ trợ ngoài app cho người crash ngay khi mở.
4. Hiểu sự chậm trễ, quyền phản hồi và giới hạn của Google Play Console và App Store Connect; không dùng review công khai để hỏi OTP, token hoặc hồ sơ khách hàng.
5. Phân biệt iOS StoreKit `RequestReviewAction`, Android Play In-App Review với **biểu mẫu báo lỗi riêng**; không giả lời gọi review API sẽ hiển thị hoặc trả lại số sao.
6. Hiểu TestFlight tester feedback và crash reports **không đại diện** toàn bộ App Store production, kể cả khi có ảnh chụp/crash details.
7. Thu thập có cấu trúc versionCode/build, iOS bundle version, OS/API, device tier, feature flag revision, network/offline state, event time và **consent-based diagnostic token**.
8. Thiết kế pipeline intake → loại spam/out-of-scope → nhận biết duplicate hợp lệ → phân loại chủ đề → đối chiếu kỹ thuật → xác minh → severity → owner/action → phản hồi → follow-up.
9. Không dùng tên hiển thị của người viết review để dò ngược danh tính thiết bị hoặc ghép Crashlytics/Keychain/account ID; chỉ nối ticket và diagnostic với **sự đồng ý, phạm vi và mã xác nhận hợp lệ**.
10. Đọc đúng Android vitals **user-perceived crash/ANR** theo daily active device-day và các ngưỡng Play đã công bố; phân biệt với ngưỡng nội bộ.
11. Đọc đúng Apple App Analytics *crashes*, *sessions*, *active devices* và giới hạn opt-in/độ trễ; không tráo *crash events/session* thành *unique device crash rate*.
12. Dùng Crashlytics, Android vitals, Xcode Organizer, MetricKit và backend observability theo ranh giới thu thập, độ trễ, symbolication/stack, coverage.
13. Áp dụng phép đối chiếu **cùng phiên bản, thời gian, kênh, OS/device và loại tác vụ**; không coi tương quan review tăng/crash tăng là bằng chứng cùng root cause.
14. Phân loại phàn nàn “mất bản nháp” thành đã có receipt, còn local `PENDING` hoặc thiếu bằng chứng, không tự tuyên đã mất dữ liệu.
15. Phân biệt retryable HTTP error/attempts, unique logical operations, idempotency receipt và trải nghiệm “Không thấy phiếu”.
16. Dùng confidence/evidence ladder và mức khẩn cấp P0/P1/P2 cho một lời phản ánh bảo mật/dữ liệu dù chưa thấy crash spike.
17. Theo dõi **response SLA**, **fix verification**, **user follow-up**, không đóng ticket chỉ vì đã gửi một câu trả lời.
18. Thực hành một tình huống tổng hợp với **180 phản hồi thô → 144 bản ghi sau triage**, tỷ lệ Android/iOS có mẫu số riêng, 80 ca kiểm thử và đáp án định lượng.
19. Viết mã Kotlin/Swift thu diagnostic tối thiểu và SQL tổng hợp đúng grain, đồng thời kiểm trường hợp telemetry thiếu, consent revoked hoặc app offline.
20. Thiết kế báo cáo sau phát hành có `source`, `metric`, `unit`, `time_window`, `as_of`, `coverage`, `owner`, `decision` và hướng hành động tiếp theo.

## 1. Câu hỏi vận hành: “Người dùng bảo app lỗi, nhưng dashboard không có gì”

Sau một bản phát hành, một review Google Play ghi *“Mở Quét tài liệu là thoát ứng dụng”*. App Store có một review nói *“Phiếu đã lưu không thấy trên web”*. Support nhận mail *“Đăng nhập hơi lâu”*. Dashboard nội bộ cho biết tỷ lệ lỗi HTTP tăng. Một kỹ sư kết luận “tất cả cùng do bản mới”, người khác phản đối “không tìm thấy crash của người viết review nên review sai”.

Cả hai kết luận đều quá sớm:
- Người dùng có thể **đúng về hiện tượng**, nhưng diễn đạt bằng triệu chứng, không phải nguyên nhân.
- Review công khai không đương nhiên có một account/device ID để ghép với crash.
- Một lỗi quét có thể crash trước khi telemetry khởi tạo; không thấy log **không chứng minh lỗi không xảy ra**.
- Phiếu chưa xuất hiện trên web có thể đang `PENDING`, xung đột revision, thiếu receipt hoặc thực sự mất; cần kiểm từng trạng thái.
- Một HTTP retry/timeout không đồng nghĩa lệnh nghiệp vụ thất bại; server có thể đã commit nhưng client mất ACK.
- Số báo cáo tăng sau release có thể do số người được phát hành tăng, người dùng dùng feature nhiều hơn, thay đổi kênh phản hồi hoặc chiến dịch nhắc review.

**Bài toán đúng:** chuyển lời kể thành **giả thuyết có thể kiểm chứng**, thu bằng chứng phù hợp, giải thích điểm còn thiếu, rồi quyết định nên sửa phần nào và thông tin lại ra sao.

## 2. Bản đồ nguồn phản hồi và đặc tính

| Nguồn | Thu được gì | Hạn chế quan trọng |
|---|---|---|
| **Google Play ratings/reviews** | Star/text, version, locale/device metadata nếu được cung cấp trong Console | Người chủ động đánh giá là mẫu tự chọn; review có thể chỉnh sửa/chậm công khai |
| **App Store ratings/reviews** | Star/text, quốc gia/vùng, version khi có, phản hồi công khai | Không cung cấp mã tài khoản nội bộ; ratings và reviews không phải tất cả active users |
| **TestFlight** | Tester comment, screenshot/crash feedback, build/OS/device filter | Là **beta cohort**, có thể biết email của người được mời trực tiếp; không tương đương production |
| **In-app “Báo lỗi”** | Reproduction steps, consent diagnostic token, feature state | Không hoạt động khi crash trước khi UI xuất hiện; người offline gửi muộn |
| **Support email/chat/ticket** | Tác động công việc, ưu tiên của người dùng, contact follow-up | Một người có thể gửi nhiều tickets, thông tin có thể thiếu/nhạy cảm |
| **Khảo sát/CSAT** | Cảm nhận, mục tiêu và mức hài lòng | Nonresponse/selection bias, không là bug event count |
| **Beta/enterprise IT** | Thiết bị/cấu hình chuyên biệt, MDM, mạng nội bộ | Khác App Store/Play Production; không cộng sample tùy ý |
| **Thiết bị/diagnostics** | Crash stack, ANR, startup, network, OS/device | Opt-in, sampling, upload delay, một số lỗi không ghi nhận |
| **Backend** | HTTP status, receipts, authz, queue, latency, server errors | Không thấy đầy đủ UI, app trước khi kết nối hoặc local-only drafts |

**Cùng một người có thể hiện diện ở nhiều nguồn** nhưng không có quyền/cơ sở để hợp nhất tùy tiện. Từ số nguồn không tự tính được số người dùng duy nhất bị ảnh hưởng.

## 3. Đơn vị đo là hợp đồng: tránh cộng “người” bằng “sự kiện”

| Tên | Một hàng/số đếm thực sự biểu thị |
|---|---|
| `review_submission` | Một lượt review đã xuất hiện trong nguồn thu thập; có thể được người viết cập nhật |
| `rating` | Một chấm sao; có thể không có văn bản |
| `support_ticket` | Một yêu cầu hỗ trợ, không phải một người duy nhất |
| `feedback_case` | Một bản ghi điều tra sau chuẩn hóa và loại duplicate **theo quy tắc cho phép** |
| `complaint_primary_category` | Một nhãn chính trong một case; một case có thể có nhiều triệu chứng phụ |
| `crash_event` | Một lần app crash |
| `unique_crashed_active_device_day` | Thiết bị hoạt động có ≥1 crash trong một ngày theo nguồn/định nghĩa |
| `ANR_event` | Một sự kiện “Application Not Responding” |
| `session` | Một phiên sử dụng theo SDK/Store definition |
| `HTTP_attempt` | Một request được gửi; retry có thể tạo nhiều attempts cho một lệnh |
| `logical_operation` | Một ý định nghiệp vụ bền vững, ví dụ lưu phiếu, với `opId` |
| `committed_business_effect` | Một mutation server được commit hợp lệ |
| `response` | Một phản hồi của đội hỗ trợ; không chứng minh issue đã giải quyết |

**Không có phép chia `48 reviews / 72 crashes` nào mang ý nghĩa tỷ lệ “reviewers bị crash”** nếu không có cùng tập mẫu/identity consent và cohort tương ứng.

## 4. Vòng kín “phản hồi → kỹ thuật → giải pháp → phản hồi lại”

~~~mermaid
flowchart TD
    A["Store review / ticket / in-app report / beta feedback"] --> B["Intake + consent + metadata"]
    B --> C["Spam/out-of-scope + allowed duplicates"]
    C --> D["Primary symptom, version/channel/OS/time"]
    D --> E{"Có link diagnostic hợp lệ?"}
    E -->|"Có"| F["Join theo support token một lần, đúng scope"]
    E -->|"Không"| G["So aggregate và giữ UNKNOWN"]
    F --> H["Crash/ANR/MetricKit/backend receipts"]
    G --> H
    H --> I{"Evidence đủ xác minh root cause?"}
    I -->|"Có"| J["Severity + owner + reproducer + fix"]
    I -->|"Không"| K["Repro plan + hỏi dữ kiện an toàn"]
    J --> L["Test/release/monitor"]
    K --> L
    L --> M["Follow-up người dùng + public reply"]
    M --> N["Verify resolved hoặc tiếp tục điều tra"]
~~~

Quy trình không được dừng tại “reply sent”. Với P0 privacy/data integrity, nhánh escalation và bảo toàn bằng chứng **đi trước** việc phân loại sentiment.

## 5. Feedback và crash telemetry là hai trục độc lập

Một crash có thể không dẫn tới review, vì người dùng đóng app, thiếu kết nối, không muốn để lại nhận xét hoặc crash trước khi support UI mở. Một review tiêu cực có thể không liên quan crash, ví dụ khó đọc chữ, quy trình đăng nhập, mức giá hoặc quyền truy cập.

**Thiết kế hai trục:**
1. Trục **trải nghiệm**: cảm nhận, ảnh hưởng, thời điểm, feature, lời kể, accessibility, khả năng tiếp tục công việc.
2. Trục **kỹ thuật**: stack trace, issue fingerprint, vitals, event time, app build, OS/device, network/API, session, DB/outbox, server receipt.

Bằng chứng nối hai trục có thể là **support diagnostic token được người dùng chủ động chia sẻ**, replay fixture cùng preconditions, hoặc thay đổi các metric aggregate phù hợp. **Không có token không biến phản hồi thành giả**; ngược lại token match chỉ tăng mức tin cậy của *một liên hệ*, không tự chứng minh tất cả complaints cùng nguyên nhân.

## 6. Google Play: review có độ trễ và người dùng có thể sửa

[Google Play Console Help — View and analyze ratings and reviews](https://support.google.com/googleplay/android-developer/answer/138230) nêu:
- Một người có thể đánh giá app một lần nhưng **cập nhật rating/review** sau đó.
- Google thường giữ ratings và reviews mới khoảng **24 giờ** trước khi công khai để chống bất thường; developer có thể xem/trả lời bản chưa công khai.
- Khi Google nghi suspicious activity, việc công khai có thể tạm dừng thêm; không coi review count chưa tăng là “không ai gặp lỗi”.
- Play Console cho phép phân tích ratings, individual reviews và review clusters; source/time filter cần theo đúng version/language/context.
- Review score công khai có tính trọng số hướng tới ratings gần đây, không đơn giản trung bình mọi sao từng xuất hiện.
- Có API **Reply to Reviews** và kênh Console; khi dùng integration phải bảo vệ token, quyền app và bản nháp trả lời.

Không dùng một review 1 sao làm “một crash report”; cũng không lấy 10 người vote 5 sao làm chứng cứ regression đã được sửa.

## 7. Google Play: phản hồi công khai ngắn, không hỏi dữ liệu riêng tư

Quy trình:
1. Xem version, chủ đề, language, ngày review, mức ảnh hưởng; không tự đoán danh tính.
2. Ưu tiên review mô tả crash/data/account access bằng lời rõ.
3. Trả lời **ngắn gọn, lịch sự, có thông tin có kiểm chứng**, tránh tranh cãi hay nói đã fix khi chưa có patch.
4. Nếu cần thêm log, hướng người dùng tới **kênh hỗ trợ bảo mật chính thức**; không đề nghị cung cấp OTP, passcode, token, private screenshots công khai.
5. Khi bản sửa thật đã có cho đúng track, có thể cập nhật reply/release notes với version, không hứa người dùng đã cập nhật.
6. Không nhắc người dùng xóa app khi còn local `PENDING` drafts.
7. Ghi response template/version/owner/audit, tránh trả lời nhầm review của app khác hoặc quốc gia khác.

Mẫu reply trung tính:

> Cảm ơn bạn đã báo lỗi khi mở tính năng Quét ngoại tuyến. Nhóm đang kiểm tra theo phiên bản và thiết bị. Nếu ứng dụng còn lưu phiếu chưa đồng bộ, vui lòng chưa gỡ cài đặt hoặc xóa dữ liệu. Bạn có thể liên hệ bộ phận hỗ trợ qua mục Liên hệ trong trang ứng dụng và cung cấp phiên bản/OS; chúng tôi không yêu cầu mật khẩu hay mã xác thực.

**Không hứa thời điểm Apple/Google phê duyệt bản vá** và không xác nhận thông tin cá nhân của người viết review từ nguồn khác trong câu trả lời công khai.

## 8. App Store Connect: rating, review và quyền reply không giống Play

[Apple — View ratings and reviews](https://developer.apple.com/help/app-store-connect/monitor-ratings-and-reviews/view-ratings-and-reviews) hỗ trợ lọc quốc gia/vùng, version, sao, review edited/responded và platform. [Apple — Respond to reviews](https://developer.apple.com/help/app-store-connect/monitor-ratings-and-reviews/respond-to-reviews) cho biết:
- Các vai trò **Account Holder/Admin/Customer Support** có thể trả lời public review (xem quyền account cụ thể).
- Chỉ **một response đang hiển thị** cho mỗi review; có thể sửa/xóa response.
- Response có thể mất **tới 24 giờ** để xuất hiện trên App Store, trong khi Console hiện trạng thái pending.
- Người viết review có thể được thông báo và có thể chỉnh sửa review sau khi nhận trả lời.
- Không đưa personal info, marketing spam, cam kết vô căn cứ; vấn đề Apple Account billing/store download thuộc scope Apple Support thích hợp.

**Rating sao không phải ticket có đường trao đổi riêng.** Không lấy Apple reviewer nickname làm khóa nối với analytics/crash telemetry.

## 9. TestFlight: feedback beta, ảnh và crash cần phân quyền

[Apple — View tester feedback](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-tester-feedback/) mô tả:
- TestFlight feedback gồm screenshot, general comments, crash-related comments, với bộ lọc build/version/OS/device.
- Developer có thể xem theo **TestFlight → Feedback → Screenshots/Crashes** hoặc API phù hợp quyền.
- TestFlight testers được mời qua email có thể có email trong detailed feedback; public-link testers thường hiện **Anonymous** nếu không cung cấp email.
- Screenshot feedback có thể chứa **ảnh phiếu thật, địa chỉ, tên người dùng**; cần review quyền truy cập, che/redact trước khi đưa issue tracker công khai.
- Crash reports từ beta có thể download trong thời hạn do Apple công bố (ví dụ tài liệu hiện nêu **120 ngày**); không coi TestFlight log store là kho lưu trữ chứng cứ vô hạn.
- TestFlight người thử nghiệm có hành vi/OS khác production, feedback thường nghiêng về tester giàu động cơ báo lỗi.
- Không cộng 12 beta feedback với 12 App Store reviews thành 24 người dùng duy nhất nếu có khả năng cùng người thử cả hai.

## 10. Chủ động xin review khác với tiếp nhận báo lỗi

**Android:** [Play In-App Review](https://developer.android.com/guide/playcore/in-app-review) áp quota do Google điều khiển; gọi API **không bảo đảm** dialog sẽ hiện và không cho app tự lấy star/review content. Google khuyên không hỏi người dùng *“Bạn có thích app không?”* hoặc dùng gate 5 sao trước khi hiện review card.

**iOS:** [StoreKit RequestReviewAction](https://developer.apple.com/documentation/storekit/requesting-app-store-reviews) có điều kiện system prompt, tối đa **ba lần trong 365 ngày** theo tài liệu ở thời điểm đối chiếu; user có thể tắt review requests, và TestFlight không hiện prompt production tương tự.

Điều này dẫn đến **hai luồng UI riêng**:
- **“Gửi phản hồi / Báo lỗi”**: biểu mẫu/đường support, có consent, mô tả và tùy chọn diagnostic; phải hoạt động cho cả phản hồi tích cực/tiêu cực.
- **“Đánh giá ứng dụng”**: Store review prompt của hệ điều hành, không tự đọc được đánh giá vừa gửi và không được dùng gating để ép người hài lòng.

Không yêu cầu review 5 sao để mở tính năng, không đổi quà lấy sao, không chặn nút báo lỗi khi user chọn điểm hài lòng thấp.

## 11. Thiết kế biểu mẫu feedback có chất lượng và tiết kiệm dữ liệu

Các trường thiết thực:

| Trường | Bắt buộc? | Cách thu |
|---|---|---|
| `category` | Nên có | Crash, Sync, Draft, Login, Accessibility, Other |
| `user_description` | Có thể có | Văn bản ngắn, cảnh báo không nhập token/PII |
| `reproduction_steps` | Có thể có | Bước 1/2/3, expected vs actual |
| `app_build` | Có trong app | Version/build string, channel |
| `os_version` | Nếu cần | Android API/iOS version, ít độ hạt cần thiết |
| `device_tier` | Nếu cần | Model/RAM class; không bắt thu IMEI/serial |
| `feature_context` | Nếu cần | `SCAN`, `OFFLINE_SYNC`, `LOGIN`, flag revision |
| `event_time` | Có nguồn | UTC instant + timezone hiển thị |
| `network_state` | Tùy chọn | Online/offline/wifi/cellular, không SSID |
| `diagnostic_consent` | **Tách riêng** | Explicit opt-in cho bundle chẩn đoán |
| `support_token` | Khi opt-in | Random one-time token, TTL, scope, không là raw user ID |
| `screenshot_attachment` | Không | Opt-in + preview/redaction, encryption/retention |
| `contact` | Không | Kênh reply, giải thích mục đích và thời hạn |

**Không yêu cầu:** OTP, password, refresh token, SSID, precise location, raw note text, phiếu khách hàng, IMEI/UDID, Keychain, file DB toàn bộ. Nếu cần thêm chứng cứ, dùng cơ chế được duyệt và yêu cầu chỉ phần dữ liệu tối thiểu.

## 12. Quy trình intake trước khi mở incident

Mỗi report vào hàng đợi với `source`, `source_event_id`, `ingested_at`, `reported_event_time` (nếu đáng tin), `app_platform`, `app_build` (nếu có), `language`, `raw_text_access_label`, `consent_scope`.

Sau đó:
1. Đặt **access controls**; raw public review có thể xem rộng, support notes/diagnostics phải hạn chế.
2. Quét nội dung bất ngờ: token/email/phiếu/ảnh và ẩn khỏi views phổ biến; không tự upload lên dịch vụ NLP bên ngoài.
3. Loại spam và trường hợp thực sự **out-of-scope**, nhưng giữ audit/rationale; không loại review 1 sao vì “không đẹp”.
4. Dedupe theo **same-source stable ID** hoặc **support case token có sự đồng ý**; không lấy hai review tương tự nhau để gán là cùng một người.
5. Gắn primary category với confidence; multi-label secondary symptoms nếu cần.
6. Chuyển P0 security/data cho on-call ngay, không chờ bulk classification.
7. Đưa các case còn lại vào issue cluster có owner/SLA, kết hợp chẩn đoán kỹ thuật khi được phép.
8. Xác nhận đã tiếp nhận khi cần; không tự chuyển `RESOLVED` sau auto-ack.

## 13. Taxonomy: triệu chứng, tác động và nguyên nhân là ba trường

Ví dụ:

| Trường | Giá trị mẫu | Ý nghĩa |
|---|---|---|
| `primary_symptom` | `SCAN_CRASH` | Người dùng thấy app thoát khi quét |
| `reported_impact` | `CANNOT_CREATE_TICKET` | Không làm được nghiệp vụ |
| `root_cause_status` | `UNVERIFIED` | Chưa có reproducer/stack |
| `hypothesized_cause` | `SCAN_CACHE_MISSING` | Giả thuyết kỹ thuật cần kiểm |
| `evidence_ref` | `crash_cluster:SCAN-314` | Chứng cứ có ACL, không là user identifier |
| `link_confidence` | `CONSENTED_TOKEN_MATCH` | Join dựa token user cung cấp |
| `triage_priority` | `P1` | Mức cần hành động |
| `owner` | `iOSLead`/`AndroidLead` | Người chịu trách nhiệm |
| `case_state` | `INVESTIGATING` | Chưa resolved |

Một review *“Không thấy phiếu”* có thể là `DRAFT_PENDING_QUESTION`, **không** tự chuyển thành `ROOT_CAUSE=DATA_LOSS`. Phân loại sentiment (`negative/positive`) **không** thay phân loại severity; một review 5 sao vẫn có thể báo rò dữ liệu nghiêm trọng.

## 14. Cơ chế xác minh: mạnh/yếu không được đánh đồng

| Mức | Dữ kiện | Điều có thể kết luận |
|---|---|---|
| **E0 — lời kể** | Một review “bị crash” | Có phản ánh cần điều tra |
| **E1 — metadata cùng cohort** | Build, OS, ngày và feature phù hợp một crash spike | Có tương quan theo nhóm, chưa phải cùng device |
| **E2 — user-consented token** | Support ticket nối với diagnostic chứa build/time/issue | Liên hệ được *case và trace* trong phạm vi đồng ý |
| **E3 — reproducer** | QA tái hiện trên B, stack và preconditions giống | Có lỗi cụ thể được chứng minh trong test |
| **E4 — remediation verified** | Regression tests, fix build, shadow comparison, cohort metrics | Có bằng chứng kỹ thuật cải thiện trong phạm vi đo |
| **E5 — user outcome confirmed** | User cập nhật, hoàn tất nghiệp vụ, support closed | Case của người đó được giải quyết theo tiêu chí |

**E2 không đồng nghĩa E3 hoặc E5.** Một token match không tự chứng minh root cause của mọi review; số liệu aggregate cải thiện cũng không xác nhận một người offline đã hồi phục.

## 15. Tính minh bạch về version và phân phối

Một app có thể cùng lúc có nhiều phiên bản, OS/ABI khác nhau:
- Android Play staged rollout, user tải thủ công, MDM/sideload, install/update lag.
- iOS App Store phased automatic update, manual download luôn có thể tiếp cận khi available, TestFlight/enterprise kênh riêng.
- Một người viết review có thể vẫn đang dùng bản cũ; version hiển thị không chắc build của lúc lỗi nếu người dùng đã update sau sự cố.
- Cần đặt `reported_build`, `diagnostic_build_at_event`, `installed_build_at_reply` thành các fields **riêng**.
- Một issue được fix trên hotfix H nhưng máy người dùng chưa cập nhật vẫn có lỗi B.
- Không gắn `fixed_in=H` thành `user_resolved=true` nếu chưa có evidence.
- Khi reply app store review, bản patch phải thực sự available theo vùng/track thích hợp.

## 16. Join phản hồi với kỹ thuật: ba cấp độ được phép

**Cấp A — Aggregate comparison:** số case `SCAN_CRASH` theo app build/OS/day đặt cạnh crash cluster theo **cùng** build/OS/day; không hề gán một review cho một device. Dùng để tạo **giả thuyết**, tìm thiết bị/luồng cần test.

**Cấp B — Ticket→diagnostic bằng token có đồng ý:** người dùng chủ động bấm **Gửi chẩn đoán**, nhận token ngẫu nhiên một lần, support trao mã với họ qua kênh tin cậy; backend cho phép nối trong **mục đích, TTL, quyền và incident** đã được thông báo. Không dùng store-review nickname, IP, device fingerprint hay thời điểm từng phút để dò cùng cá nhân.

**Cấp C — Server business evidence:** khi người dùng đã xác thực trong hỗ trợ chính thức, có thể kiểm `opId`, `receipt`, owner account và data status theo quy trình bảo mật/cấp quyền; **không** gộp business PII vào analytics stack trace. Dữ liệu này cần role riêng, có audit và tối thiểu hóa.

Nếu một review không có diagnostic token, ghi `CORRELATION_LEVEL=AGGREGATE_ONLY/UNKNOWN`. Mọi nguồn dữ liệu chưa có coverage phải được ghi **không quan sát được** thay vì suy review sai.

## 17. Quy tắc match phải có negative evidence và khả năng giải thích

Một ticket và một crash có cùng app build/OS/giờ **chưa đủ chứng minh cùng device**. Khi dùng token hợp lệ, vẫn cần:
- Khớp token, **purpose và TTL**; token dùng xong hoặc revoke không dùng tiếp.
- Khớp platform, build tại event, event time với time zone chuẩn, feature context.
- Chẩn đoán có stack group/issue fingerprint xác thực, không chỉ “app bị đóng”.
- Nếu token hiện trên **nhiều sessions hoặc accounts**, không auto-match; cần owner xác minh.
- Nếu trace thiếu, giữ `NO_MATCH_FOUND` chứ không đặt `FALSE_REPORT`.
- Nếu stack khác mô tả, giữ `CONFLICTING_EVIDENCE` và tái hiện cả luồng UI.
- Store review không có token thì **không cố phỏng đoán** cùng case từ nickname/city/IP.

Một record match tốt chứa `support_case_id`, `diagnostic_envelope_id`, `issue_fingerprint`, `event_build`, `event_time`, `consent_receipt_ref`, `policy_version`, `matched_at`, `match_method`; access restricted, không chứa raw token sau khi đã thay bằng one-way scoped lookup/expiry.

## 18. Android vitals: đúng tử số/mẫu số trước khi phản hồi reviewer

[Android Developers — Crashes in Android vitals](https://developer.android.com/google/play/vitals/crash) mô tả:

\[
r_{\mathrm{crash,perceived}}=
100\frac{\text{daily active devices có ≥1 user-perceived crash}}
{\text{daily active devices trong cùng cohort/ngày}}.
\]

Tại thời điểm đối chiếu, Google Play nêu **overall bad behavior threshold ≥1,09%** và **per phone model ≥8%** cho *user-perceived crash rate*. Tỷ lệ **ANR user-perceived** có overall threshold **≥0,47%**, per phone model **≥8%** theo [Android Developers — ANRs](https://developer.android.com/google/play/vitals/anr).

Cần chú ý:
- `User-perceived crash` là crash trong lúc người dùng đang sử dụng, không phải mọi background exception; trên Wear OS có ngoại lệ diễn giải riêng.
- `Daily active user` của vitals thực chất được Google định nghĩa trên **một device trong một ngày**, nhiều sessions vẫn là một active device-day; không phải MAU hay số account trên server.
- Một device có 3 crash trong cùng ngày **được tính một lần trong tử số device-based**.
- Một device vừa crash vừa ANR có thể xuất hiện trong cả hai tử số; không cộng 2 chỉ số thành unique impacted devices.
- Overall/per-model threshold của Google là tiêu chí Play quality/discoverability; **không thay** quy trình incident nội bộ với ngưỡng thấp hơn hoặc P0 dữ liệu.
- Google Play data có scope, độ trễ và điều kiện gửi riêng; **mã giả lập telemetry trong bài không là báo cáo Play Console thật**.

Nếu backend ghi 96 request lỗi nhưng Android vitals có 72 crash-affected devices, không có phép chia 96/72 nào được gọi là “tỷ lệ app crash do backend”.

## 19. Android Vitals không thay Crashlytics hoặc support case

| Nguồn | Mạnh ở | Có thể không thấy |
|---|---|---|
| **Play Android vitals** | Tỷ lệ user-perceived crash/ANR, device models, Android API, visibility quality | Context nghiệp vụ private, nguyên nhân người dùng nghĩ mất phiếu |
| **Firebase Crashlytics** | Stack cluster, crash/nonfatal, breadcrumbs/custom keys theo SDK/consent | Devices chưa gửi, crash trước SDK init, người không consent, ANR version limitations |
| **App structured telemetry** | Screen/feature transitions, offline queue state, network outcome, trace redacted | OS process kill trước log flush, tác vụ chưa instrument |
| **Support diagnostic** | Expected vs actual và impact người dùng, screenshot khi opt-in | Có thể thiếu technical stack |
| **Backend metrics** | HTTP/DB/receipts, authz, queue age, timeout/5xx | Thiết bị offline, lỗi vẽ UI, thao tác chưa gửi request |

[Firebase — Customize Crashlytics crash reports](https://firebase.google.com/docs/crashlytics/customize-crash-reports) hỗ trợ custom keys/logs/IDs và opt-in reporting. **Khả năng API cho phép ghi user IDs không có nghĩa nên gắn email/account thật vào báo cáo crash.** Chỉ chọn metadata có lý do, disclosure/consent và retention thích hợp.

**Mẫu key an toàn:** `feature=SCAN`, `build=72010`, `screen=OfflineScanner`, `network=offline`, `cache_state=EMPTY`, `sync_state=PENDING` (không gồm ticketId, coordinates, token, tên khách hàng).

## 20. iOS: crashes, sessions và active devices là ba đại lượng khác

[Apple — App Store Connect Analytics metric definitions](https://developer.apple.com/help/app-store-connect-analytics/reference/metrics-definitions) nêu:
- **Crashes** là tổng sự kiện crash từ tập thiết bị có telemetry đủ điều kiện.
- **Sessions** tính khi app được dùng ít nhất **2 giây**; một thiết bị có thể có nhiều sessions.
- **Active Devices** là thiết bị có ít nhất một session trong kỳ.
- Usage metrics dựa trên **users chọn chia sẻ analytics**, có ngưỡng đủ dữ liệu/ẩn ô nhỏ và có thể báo trễ.
- **Installations/first downloads** không thể dùng làm active-session denominator.
- Trong một dashboard tùy biến có thể tính `crash_events/sessions` để mô tả **average crash events per session**, và tính `unique_crashed_devices/active_devices` nếu có coverage/device scope hợp lệ. **Hai số không phải một metric.**

Với Apple Analytics, không giả có cùng device ID hay một raw trace để nối từng review. Xcode Organizer/Apple diagnostics có thể nhận crash reports chỉ từ tập người chia sẻ; app-specific SDK khác Apple report về scope.

## 21. iOS Crash Reports, Xcode Organizer và MetricKit

[Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs) yêu cầu:
1. Giữ đúng `.xcarchive`/dSYM/executable UUID cho từng build App Store/TestFlight; symbolicate stack trước phân loại root cause.
2. Dùng Xcode Crashes Organizer và device logs theo nguồn được phép; **jetsam, watchdog, invalid signature, thermal events** có thể không xuất hiện trong Crashes Organizer.
3. Một app bị kill do thiếu bộ nhớ có thể làm người dùng thấy “tự thoát” nhưng không có crash stack như exception; cần jetsam reports và memory/thermal diagnostics.
4. `OSLog`/MetricKit có thể bổ sung ngữ cảnh cho các tình huống khác nhau, nhưng không đưa PII vào public logs.
5. MetricKit performance/diagnostic payload có lịch cập nhật/độ trễ/OS support, **không phải live feed đầy đủ mọi thiết bị**.
6. TestFlight testers gửi crash reports theo cơ chế beta; không coi TestFlight sample là App Store sample.
7. Một review App Store vẫn có giá trị triage kể cả khi Organizer **chưa có** stack tương ứng.

App Store Connect Analytics có thể trễ vì data opt-in, batching và privacy; thống kê `0` ở một segment mới **không chứng minh không có sự cố**.

## 22. Kotlin: diagnostic envelope tối thiểu và consent tách rời

Đây là ví dụ mẫu dữ liệu ứng dụng Android **trước khi** được phép gửi; không triển khai mạng, upload hay thu identifier thật. Sản phẩm cần tích hợp UI chọn gửi, policy/SDK disclosure, validation và storage an toàn.

~~~kotlin
enum class FeedbackCategory {
    SCAN_CRASH, DRAFT_PENDING, AUTH_TIMEOUT,
    SYNC_DELAY, ACCESSIBILITY, OTHER
}

data class FeedbackInput(
    val category: FeedbackCategory,
    val description: String,
    val agreedToDiagnostics: Boolean
)

data class SafeDeviceContext(
    val appVersion: String,
    val build: String,
    val osApi: Int,
    val feature: String,
    val networkState: String,
    val cacheState: String
)

data class FeedbackEnvelope(
    val category: FeedbackCategory,
    val sanitizedDescription: String,
    val context: SafeDeviceContext?,
    val diagnosticsIncluded: Boolean
)

fun makeFeedbackEnvelope(
    input: FeedbackInput,
    context: SafeDeviceContext
): FeedbackEnvelope {
    // This simple demo does NOT fully sanitize untrusted text.
    // Production: DLP scanning, max length, redaction and review.
    val text = input.description.take(500).trim()

    return FeedbackEnvelope(
        category = input.category,
        sanitizedDescription = text,
        context = if (input.agreedToDiagnostics) context else null,
        diagnosticsIncluded = input.agreedToDiagnostics
    )
}
~~~

**Giới hạn bảo mật:** `.take(500)` chỉ giới hạn chiều dài, **không** xóa token/email/ảnh/PII. Trước khi đưa vào production, phải có hướng dẫn không nhập dữ liệu nhạy cảm, **redaction/DLP được kiểm**, encryption, access controls, data deletion và một dạng consent có bằng chứng. Không để `SafeDeviceContext` mặc nhiên chứa install ID, precise location, raw API path hoặc account ID.

## 23. Swift: phân biệt report user chủ động gửi và telemetry chạy nền

Ví dụ Core Swift, không phụ thuộc UI hay SDK analytics bên thứ ba:

~~~swift
import Foundation

enum FeedbackTopic: String, Codable {
    case scanCrash, pendingDraft, loginDelay, syncDelay
    case accessibility, other
}

struct TechnicalContext: Codable {
    let marketingVersion: String
    let buildString: String
    let operatingSystem: String
    let feature: String
    let offline: Bool
}

struct FeedbackPayload: Codable {
    let topic: FeedbackTopic
    let summary: String
    let context: TechnicalContext?
    let consentForDiagnostics: Bool
    let submittedAtUTC: Date
}

func prepareFeedback(
    topic: FeedbackTopic,
    summary: String,
    userOptedIn: Bool,
    technicalContext: TechnicalContext,
    now: Date
) -> FeedbackPayload {
    // Truncation is NOT enough to remove personal data.
    let trimmed = String(summary.prefix(500))
    return FeedbackPayload(
        topic: topic,
        summary: trimmed,
        context: userOptedIn ? technicalContext : nil,
        consentForDiagnostics: userOptedIn,
        submittedAtUTC: now
    )
}
~~~

SwiftUI có thể lấy `@Environment(\.requestReview)` để **xin đánh giá Store**, nhưng API này **không liên quan hàm `prepareFeedback`**. Người từ chối diagnostics vẫn nên được gửi mô tả lỗi bằng kênh chính thức khi có thể, không bị chặn sử dụng.

Phần payload trên không ghi raw screenshot, Keychain, access token, app sandbox contents hay email; người dùng chọn ảnh cần preview/crop/redact riêng trước khi upload.

## 24. Backend: HTTP lỗi, timeout và receipt là những trạng thái khác

Một phản ánh *“Phiếu bấm lưu nhưng vòng tròn chạy mãi”* có thể liên quan:
- UI network timeout.
- Request có **commit server nhưng response ACK bị mất**.
- Auth token hết hạn và refresh chờ.
- Conflict `409/412` do revision thay đổi.
- `429` throttling, `5xx` backend failure.
- Device offline: chưa gửi request.
- User dùng account khác nên không thấy phiếu được owner A lưu.

**Không** coi HTTP attempts là unique operations. Một operation `opId` có thể retry ba lần, server commit **một** lần, và UI vẫn báo `PENDING` cho đến khi nhận receipt.

Bảng đối soát nên có:
- `accountScope`, `opId`, `expectedRevision`, `requestAttemptId`, `responseStatus`, `serverLedgerReceipt`, `eventTime`, `ingestTime`, `clientObservedState`.
- `PENDING/UNKNOWN_OUTCOME/ACKED/CONFLICT` có nghĩa định danh; không gọi `SYNCED` chỉ vì `POST` được gửi.
- Backend record phải có quyền xác thực/authorization; support không được mở private user data theo yêu cầu qua review công khai.

## 25. Bài toán “nháp mất” cần kiểm ba lớp

| Lớp | Ví dụ trạng thái | Kết luận được phép |
|---|---|---|
| **Local device** | Draft còn trong DB/outbox, `PENDING` | Đã lưu local; **chưa chắc** lên server |
| **Transport/worker** | HTTP timeout hoặc WorkManager/BGTask chưa chạy | Chưa thể suy server không commit |
| **Backend authoritative** | Ledger có receipt/revision, resource đúng account | Business mutation đã được server ghi nhận |
| **UI read model** | List chưa refresh/nhầm account/cache stale | Có thể ẩn item dù server đã lưu |

Một ticket “không thấy phiếu” cần đi theo state machine và account scope:
1. Không khuyên uninstall/clear data trước khi bảo toàn draft.
2. Hỏi user đang online/offline, app build và last-known status (không yêu cầu nội dung phiếu).
3. Nếu có consent/support rights, kiểm local pending hoặc support diagnostic **không chứa raw draft**.
4. Backend điều tra opId/receipt với kiểm quyền.
5. `NO_RECEIPT` khác `CONFIRMED_LOST`; nếu không đủ evidence thì `INSUFFICIENT_EVIDENCE`.
6. Khi có confirmed data loss, escalate P0/P1 theo impact, không chờ đánh giá sao thấp.

## 26. Liên hệ lời phàn nàn chậm với latency và resource

“App chậm” có thể là:
- Cold start (Android App Startup; iOS launch path).
- UI main-thread freeze/ANR/hang.
- Ảnh quá lớn, offline DB query/transaction trên main thread.
- Network P95 tăng và request retries.
- Phần cứng low-RAM/thermal/battery saver.
- Quyền truy cập camera/lần đầu OS prompt, perceived wait không được instrument.
- Animation/skeleton/empty screen thiếu mô tả tiến độ.

**Không kết luận do server chỉ vì HTTP P95 tăng.** Cần span tương ứng `screen=scan`, `stage=load_cache`, `duration_ms` đủ tin cậy và không chứa path/PII; đối chiếu Android vitals ANR, iOS hangs/hitch/memory và UI reproduction.

Tách `P50/P95 latency` khỏi **% trải nghiệm bị chậm**. P95 2.000 ms nghĩa vị trí phân vị của các samples đo được, không phải “95% users bị chậm 2 giây”; sample có bias và đa số requests có thể lặp từ một thiết bị.

## 27. Feedback về accessibility, permission và UX có thể không có crash

Ví dụ:
- VoiceOver không đọc nút “Gửi”, TalkBack bỏ qua trạng thái đồng bộ.
- Dynamic Type làm CTA ngoài màn hình.
- Dark mode khiến “PENDING” có contrast thấp.
- Xin quyền camera trước khi người dùng hiểu mục đích.
- Người dùng nghĩ bấm “Lưu” lên server, nhưng app chỉ lưu local và không có nhãn trạng thái.
- Không có mạng, UI loading spinner không chỉ ra nên thử lại khi nào.
- Feedback từ người dùng máy yếu có bug touch target nhưng không có telemetry crash.

**Phân tích trọng tâm là task completion và khả năng khắc phục**, không phải chỉ crash/ANR. Các báo cáo nhỏ nhưng ảnh hưởng nhóm cần hỗ trợ tiếp cận có thể được ưu tiên cao, dù số review thấp.

## 28. Biến chiều dài cửa sổ và múi giờ thành chứng cứ minh bạch

Để so hai nguồn, phải xác định:
- **Feedback window:** người dùng gửi lúc nào? giờ nhận lúc nào? review được Store công khai lúc nào?
- **Technical event window:** crash/ANR/HTTP event occurred lúc nào? client offline gửi về muộn không?
- **Version at event:** bản lúc xảy ra lỗi, khác bản lúc người dùng đăng review.
- **Timezone:** UTC instant và local presentation (ví dụ UTC+7) nhất quán; không so report theo midnight UTC với support shift midnight local mà không ghi.
- **Sample coverage:** Play user-perceived device-days, Apple opt-in sessions, support received cases đều có mẫu số riêng.
- **As-of:** một báo cáo 12/12 có thể thiếu Google public reviews và Apple crash signals chưa ingest; bản cập nhật phải giữ lịch sử snapshot.

Ví dụ một review viết ngày 12/12 nhưng được public ngày 13/12 và người dùng báo app đã crash ngày 11/12: không được đặt tất cả sự kiện vào 13/12. `reported_event_time` có thể là giờ ước lượng của user; cần ghi độ tin cậy thay vì bịa UTC chính xác.

## 29. Tranh luận tỷ lệ bằng mẫu số phù hợp, không bằng cảm giác

Có thể có 60 feedback tiêu cực trong 180 submissions nhưng không thể kết luận **“33% người dùng ghét app”**, vì:
- 180 là submissions tự chọn, không phải unique users hoặc toàn bộ active users.
- Một người có thể gửi nhiều ticket/review; review Store và support không thể ghép mặc định.
- Kênh nhận báo lỗi được quảng bá ngay sau release có thể tăng số reports mà lỗi thực không tăng tương ứng.
- Store có độ trễ hiển thị, App Analytics có opt-in và reporting lag.
- Người dùng gặp lỗi nặng có thể **không thể mở app để gửi feedback**.
- Nhiều phản ánh thuộc tính năng mới với user count nhỏ, gây lệch theo exposure.

**Tỷ lệ có nghĩa trong nội bộ:** `54 SCAN_CRASH /144 triaged records =37,5% các bản ghi triage`, không phải `37,5% devices crash`. Tỷ lệ Android `72/2400=3% user-perceived crash-affected device-days` là đại lượng khác, không lấy `54/72` làm case capture rate khi chưa có join hợp lệ.

## 30. Ưu tiên issue theo severity, impact và confidence

Định nghĩa severity **theo tác động**, không theo số review hay cảm xúc đơn thuần:

| Mức | Ví dụ | Hành động |
|---|---|---|
| **P0** | Lộ dữ liệu user A cho B, mất draft duy nhất có chứng cứ, lộ token, chuyển tiền/đơn lặp | Ngăn tác hại ngay, incident command/Security/Data, bảo toàn logs, thông báo nếu nghĩa vụ yêu cầu |
| **P1** | Crash/ANR diện rộng ở tác vụ chính, cản phần lớn user làm việc | On-call và owner root cause, xem pause/flag/hotfix, cập nhật support |
| **P2** | Tính năng phụ lỗi nhưng có workaround đã được kiểm, chậm cục bộ | Sprint ưu tiên có deadline, kênh follow-up |
| **P3** | Copy/layout/gợi ý UX không chặn tác vụ | Product backlog, response hợp lý |

Thêm **evidence confidence** E0..E5 từ mục 14. P0 có thể bắt đầu E0 theo báo cáo nhạy cảm và cần **triage khẩn** để xác thực; không trì hoãn chỉ vì chưa có Crashlytics count.

Mức độ ảnh hưởng phải có scope: `Android 7.2.0 low-RAM scan`, `iOS 7.2.0 scanner on offline cache`, không ghi “mọi users crash” khi chỉ đo subset.

## 31. Ưu tiên phản hồi ít người nhưng ảnh hưởng lớn

Một ca **thanh toán/đăng nhập bất hợp pháp** hoặc **lộ dữ liệu** có thể đáng ưu tiên hơn 50 review về màu sắc. Ngược lại, một complaint chậm nhưng không có crash stack không được mặc định thấp nếu người dùng chuyên biệt không thể hoàn thành công việc.

RACI đề xuất:
- **Support Lead:** tiếp nhận, phân loại, xác nhận trạng thái case và câu trả lời.
- **SRE/Analytics:** nguồn đo, thiết bị/cohort, time windows, coverage, alert.
- **Android/iOS Leads:** triage stack, reproducer trên đúng build/device, correction/test.
- **Backend/Data:** receipt/owner/opId, authz, data integrity.
- **Security/Privacy:** consent/join policy, dữ liệu nhạy cảm, nghĩa vụ phản hồi.
- **QA:** release-like in-place/device tests và negative assertions.
- **Incident Commander:** quyết định P0/P1, containment và tiêu chí chuyển monitoring/close.
- **Product:** user journey, ưu tiên trải nghiệm, tiếp cận và ngôn ngữ giao tiếp.

Một case có thể cần nhiều owners nhưng phải có **một accountable owner** chịu trách nhiệm trạng thái và lần liên hệ tiếp theo.

## 32. Phân tích cảm xúc/AI clustering không thay xác minh kỹ thuật

Topic clustering hoặc LLM có thể giúp tìm “quét”, “sập”, “chậm”, “nháp” trong đa ngôn ngữ. Nhưng:
- Review có sarcasm, tiếng địa phương, lỗi gõ hoặc chữ viết tắt; sentiment dễ sai.
- Một review chứa “đã sửa” và “vẫn sập” cần xem chủ ngữ/thời gian.
- Không gửi raw review/support chứa PII hoặc ảnh riêng tư ra dịch vụ không được duyệt về dữ liệu.
- Một cluster NLP `SCAN_CRASH` chỉ là **label hypothesis**; root cause cần stack/trace/reproducer.
- `confidence` của classifier không phải **xác suất user bị crash**.
- Human QA kiểm mẫu theo ngôn ngữ, quốc gia, version, accessibility/low-rating bias.
- Khi taxonomy đổi, lưu `taxonomy_version` và reclassify history có audit, tránh kết luận tỷ lệ tăng do label mới.
- Người dùng có quyền phản đối auto classification nếu nó dẫn tới quyết định hỗ trợ bất lợi theo chính sách tổ chức.

Một bot không được tự trả lời “đã sửa” hay đóng P0 ticket chỉ vì sentiment chuyển dương.

## 33. SLA phản hồi và thời điểm vấn đề thực sự được giải quyết

Ba đồng hồ cần tách:
1. **Time to first acknowledgment:** ticket nhận→người dùng biết đã tiếp nhận.
2. **Time to meaningful update:** ticket nhận→có thông tin kiểm chứng, workaround an toàn hoặc trạng thái điều tra.
3. **Time to resolution:** issue/recovery confirmed→case đóng theo quy trình.

Không coi email auto-ack là lần giải quyết. Không hứa app hotfix sẽ đến đúng một giờ khi còn App Review/Play review hoặc thiết bị offline.

Định nghĩa case state:
- `NEW`, `TRIAGED`, `INVESTIGATING`, `AWAITING_USER`, `MITIGATED`, `FIX_AVAILABLE`, `USER_CONFIRMED`, `RESOLVED`, `REOPENED`.
- `MITIGATED` có thể chỉ nghĩa là tránh màn scan nâng cao, **không** phải app bug đã sửa.
- `FIX_AVAILABLE` chỉ đúng nếu bản sửa có trên đúng kênh/vùng/version compatibility.
- `RESOLVED` cần evidence hoặc quy tắc auto-close được phê duyệt; reopen case khi user còn thấy lỗi.

Khi đo SLA, dùng ticket cohorts và giờ nghiệp vụ rõ ràng; không dùng P95 crash events làm thời gian hồi đáp.

## 34. Public review response và private support note có phạm vi khác

**Public review reply** nên: ghi nhận vấn đề, mô tả điều đã kiểm, cung cấp đường support chính thức; không nêu identifier, trạng thái tài khoản hoặc lịch sử giao dịch.

**Private support note** có thể: ticket ID, build, OS, consent token, reproduction state và evidence refs với ACL; không phải mọi support agent có quyền backend data. Nếu có một review vi phạm điều khoản công khai, dùng chức năng report concern của Store theo hướng dẫn, không đăng danh tính người viết.

Quy tắc trả lời có thể theo trạng thái:
- `INVESTIGATING`: “Chúng tôi đang kiểm tra trên phiên bản X; xin liên hệ qua kênh chính thức với build/OS.”
- `MITIGATED`: “Có thể tạm tránh chức năng Y **nếu workaround đã được QA xác nhận**; giữ dữ liệu local.”
- `FIX_AVAILABLE`: “Bản H đã được cung cấp ở kênh phù hợp, bạn có thể thử cập nhật qua Store chính thức.”
- `RESOLVED`: “Kỹ thuật đã xác nhận lỗi được xử lý trong test và chúng tôi đã theo dõi; vui lòng phản hồi nếu còn gặp trên phiên bản H.”

Trước khi gửi câu “Bản H đã có”, bắt buộc có **provider state thực**, không chỉ CI build passed.

## 35. Quyền riêng tư: diagnostic token không phải giấy phép giám sát vô hạn

Khi thiết kế join có consent:
- Support giải thích dữ liệu được gửi, mục đích, thời hạn giữ, ai có quyền truy cập.
- Tách checkbox **“Tôi đồng ý gửi thông tin chẩn đoán kỹ thuật”** khỏi nút **“Gửi phản hồi”**.
- Dùng token ngẫu nhiên có entropy đủ, TTL ngắn, theo incident/purpose, **không phải stable user tracker**.
- Khi token expired/revoked, không tiếp tục join bằng IP/UA/timestamp.
- Scrub app logs: không raw access/refresh token, OTP, số hợp đồng, nội dung phiếu, địa chỉ chính xác, ảnh tài liệu.
- Raw Store review là public ở bối cảnh Store **không đồng nghĩa được phép gắn với account nội bộ**.
- TestFlight tester được mời email có thể hiện email trong Console; không tự thêm vào bug tracker công khai.
- Cập nhật privacy notices, permissions, SDK declarations/Data Safety/App Privacy và deletion/retention contracts.
- Với incident privacy nghiêm trọng, Security/Legal quyết định preservation/notification theo luật; không tự gửi thông tin tài khoản lên public reply.
- Hạn chế long-tail cohort `single account × device × exact time` vì dù không có tên vẫn có thể suy danh tính.

## 36. Correlation không chứng minh cùng root cause

Ví dụ sau release, Android crash tăng và Google Play review “không đăng nhập” tăng. Có thể:
1. Cùng bug trong startup auth init gây crash.
2. Hai bug riêng: scan crash và backend auth timeout.
3. Review nói bản B nhưng crash telemetry thuộc bản A.
4. Một nhóm MDM ngoài Play đang gặp lỗi xác thực mà vitals không bao phủ.
5. User đang trên app version khác nhưng đánh giá cùng ngày.
6. Một campaign hỗ trợ thúc đẩy người dùng báo lỗi làm reviews tăng.
7. Latency backend tăng từ thời điểm khác, vô tình trùng release.

Muốn kết luận, cần **đường giả thuyết → dấu hiệu → thiết bị/route/test preconditions → stack/backend trace → kiểm phản ví dụ → fix validation**. Không đủ thì ghi `ROOT_CAUSE_UNVERIFIED`, không xây câu chuyện đẹp để đóng incident.

## 37. Dấu hiệu đáng tin: phân nhóm theo đúng task và build

Một bảng incident issue group nên có:
- `group_id`: `SCAN-314` Android, `SCAN-I902` iOS, `SYNC-RETRY`, `LOGIN-TIMEOUT`.
- `platform`: Android/iOS; `build`: Android versionCode, iOS marketing+CFBundleVersion.
- `feature`: scan, offline draft, login, sync.
- `first_seen`, `last_seen`, `first_feedback_time`, `first_technical_event_time` tách nhau.
- `crash_fingerprint`/stack group, rate theo mẫu, affected device tier.
- `feedback_report_count` và `linked_with_consent_case_count`.
- `sample_source`, `coverage`, `ingest_lag`, `as_of`.
- `root_cause_state`, `test_run`, `release_fix`, `support_update_due`.

**Không ghi số `linked_with_consent_case_count` là unique crashed devices**; một case có thể chứa nhiều báo cáo, trong khi crash console có thể không có user token hoặc có nhiều events trên một máy.

## 38. Phản hồi được gửi khi offline: giữ event time và giới hạn

Một người dùng chọn “Báo lỗi” lúc 11:00 offline, app lưu phản hồi local; WorkManager/BGTask gửi lúc 17:00 khi có mạng. Cần:
- Dùng `created_at_device` với trust/clock-skew note và `received_at_server`.
- Gắn event ID để dedup **nhiều HTTP retries**, giữ status local `PENDING/QUEUED/SENT/ACKED` rõ.
- Nếu server nhận thành công nhưng client mất ACK, retry **cùng submission ID**, không tạo feedback case lần hai.
- Không xóa hoặc tự gửi screenshot khi user chưa đồng ý.
- Có nút **Hủy** nếu phản hồi chưa gửi và privacy policy cho phép; sau server receipt hướng dẫn yêu cầu xóa dữ liệu theo policy.
- Không hứa background work chạy đúng giờ hoặc app luôn có mạng.
- Khi người dùng A logout/B login, không để B gửi kèm diagnostic/screenshot của A.
- Phản hồi có thể đến sau hotfix; dùng build **tại thời điểm gặp lỗi**, không gắn sai release H.

## 39. Dashboard và alert nên có guardrails “có thể quyết định gì”

| Phần dashboard | Chỉ số | Hành động được phép |
|---|---|---|
| **Voice of user** | Feedback cases theo source, category, build, severity, trend, text redacted | Chọn tác vụ cần reproduce, giao owner |
| **Stability Android** | Vitals user-perceived crash/ANR theo ngày/model/build | Cân nhắc incident/play rollout; không tự suy review user |
| **Stability iOS** | Crashes/sessions và opt-in active, Organizer clusters, MetricKit | Ưu tiên iOS reproducer; không yêu cầu Apple user IDs |
| **Backend** | HTTP retry, p95 latency, opId receipts, 403/409, pending age | Điều tra authz/outbox; không nói mọi 5xx mất data |
| **Evidence** | Consent-linked cases, no-match/unknown, reproducer pass/fail | Chuyển E1→E3 khi đủ chứng cứ |
| **Response** | First acknowledge, meaningful updates, fix available, reopened | Điều phối support, không auto-close |
| **Quality** | Data coverage, lag, time-zone, taxonomy changes, public review delay | `PROVISIONAL/HOLD` khi missingness cao |

Alert tốt có version/cohort/owner và **triage destination**, không chỉ một biểu đồ màu đỏ. Đặt ngưỡng theo chính sách nội bộ cộng hard stops dữ liệu; Google Play thresholds chỉ là một tín hiệu chất lượng riêng.

## 40. Điều kiện chấp nhận một kết luận “phản hồi đã được xử lý”

| Cổng | `PASS` khi | Nếu thiếu |
|---|---|---|
| `PRIVACY` | Consent/token/ACL/redaction/deletion phù hợp | **BLOCK**, không liên kết riêng tư |
| `SEMANTICS` | Feedback case vs review vs affected device vs session rõ | **HOLD** |
| `WINDOW` | Version, event-time, ingest-time, as-of và source coverage rõ | **HOLD** |
| `TRIAGE` | Spam/dedupe có audit, category không ép root cause | **HOLD** |
| `ROOT_CAUSE` | Reproducer/stack/backend evidence phù hợp, negative cases kiểm | `UNVERIFIED` |
| `DATA` | Draft/outbox/receipt/account authorization kiểm an toàn | **BLOCK nếu mất/lộ data** |
| `FIX` | Regression test và release có trên đúng kênh, không chỉ PR merged | `NOT_VERIFIED` |
| `USER` | Case được cập nhật/đóng theo tiêu chí có evidence hoặc follow-up owner | `OPEN` |
| `METRICS` | Denominator và telemetry lag/opt-in đúng, mẫu đủ | `INSUFFICIENT_EVIDENCE` |
| `INCIDENT` | P0/P1 đã có quyết định và audit, rollout/kill switch đúng scope | Giữ monitoring |

**Người dùng không phải chứng cứ “quấy rối” chỉ vì kỹ thuật thiếu log.** Khi không có đủ dữ liệu, hành động đúng là hỗ trợ, repro, theo dõi và ghi bất định; không ép verdict `PASS`.

## 41. Ma trận 80 ca kiểm thử chất lượng thu phản hồi và đối soát

**PM-01 đến PM-80** là **test design**, chưa phải 80 ca đã chạy. Mỗi ca thực thi cần `build`, `device/OS`, `source`, `time_window`, `testRunId`, `expected`, `actual`, `privacyConsentState`, `reviewer`, `status`; nếu chưa chạy phải để **`NOT_RUN`**. Các ký hiệu chỉ ra **oracle**, không chứng minh app hiện có đã đáp ứng.

| Mã | Input/tình huống | Expected / điều kiện không được suy |
|---|---|---|
| **PM-01** | Google Play review mới chưa public | Có thể developer thấy/trả lời, báo độ trễ |
| **PM-02** | Play review được user sửa từ 1→3 sao | Update của một review, không một user mới |
| **PM-03** | Play review spam bị giữ | Không coi số public bằng mọi submissions |
| **PM-04** | Play review thiếu version | Giữ `UNKNOWN_BUILD`, không gán B |
| **PM-05** | Một người gửi hai support tickets | Dedupe chỉ có token/ID phù hợp |
| **PM-06** | Hai review văn bản giống nhau | Không coi là cùng danh tính |
| **PM-07** | App Store review reply đang pending | Không hứa public ngay |
| **PM-08** | App Store rating không có comment | Không bịa symptom category |
| **PM-09** | TestFlight tester email invitation | Email PII, access restricted |
| **PM-10** | TestFlight public-link Anonymous | Không suy email qua IP/time |
| **PM-11** | TestFlight screenshot chứa phiếu | Redact/ACL trước issue tracker |
| **PM-12** | TestFlight crash thiếu context | Repro cần thêm evidence |
| **PM-13** | Android Play In-App Review bị quota | Không coi dialog không hiện là bug |
| **PM-14** | Android hỏi “Thích app?” trước rate | Vi phạm hướng dẫn Store, không gate |
| **PM-15** | iOS RequestReviewAction không hiện | Hành vi hợp lệ; không ép |
| **PM-16** | Feedback UI khi app crash trước launch | Có kênh support ngoài app |
| **PM-17** | Form người dùng không đồng ý diagnostics | Gửi lời kể không kèm telemetry |
| **PM-18** | Form đính kèm ảnh có số hợp đồng | Redaction/preview trước upload |
| **PM-19** | Form chứa access token trong mô tả | DLP/redaction, tránh log |
| **PM-20** | Form `onResume` tự gửi lại | Stable submission ID, không duplicate |
| **PM-21** | 180 raw gồm 12 out-of-scope | Chỉ loại có lý do/audit |
| **PM-22** | 24 duplicates trong private channels | Dedupe hợp lệ, không join public review |
| **PM-23** | 144 retained records, một category mỗi row | Category totals=144 |
| **PM-24** | 54 scan complaints | Không bằng54 unique crash devices |
| **PM-25** | Review cùng build/time như crash | Aggregate correlation thôi |
| **PM-26** | Review nickname giống support name | Không auto-join account |
| **PM-27** | 20 consent tokens đúng scope | Có thể match trace theo TTL |
| **PM-28** | Diagnostic token hết hạn | Không tiếp tục truy dữ liệu |
| **PM-29** | User rút consent sau gửi | Tôn trọng deletion/retention |
| **PM-30** | Support agent thiếu data access | Không bypass ACL bằng ticket |
| **PM-31** | 12 Android token→cluster AN-314 | Ghi 12 linked cases, không devices |
| **PM-32** | 4 iOS token→cluster IS-902 | Ghi 4 linked cases, không Apple IDs |
| **PM-33** | 4 consent tokens không thấy crash | `NO_MATCH`, không `FALSE_REPORT` |
| **PM-34** | 34 store scan reviews không có token | Không fingerprint để match |
| **PM-35** | Android baseline20/4000 crash | 0,500% |
| **PM-36** | Android B72/2400 crash | 3,000%, hơn1,09% Play reference |
| **PM-37** | Android baseline8/4000 ANR | 0,200% |
| **PM-38** | Android B24/2400 ANR | 1,000%, hơn0,47% reference |
| **PM-39** | Android low-RAM model36/300 crash | 12,000%, hơn8% per-model |
| **PM-40** | Non-low-RAM Android36/2100 crash | ≈1,714% |
| **PM-41** | Một máy có 4 crash trong ngày | Một unique crashed device-day |
| **PM-42** | Một máy vừa crash vừa ANR | Không cộng tử số thành unique people |
| **PM-43** | Android vitals vs SDK crash group | Đối chiếu scope/lag, không auto-equal |
| **PM-44** | Device không có Play Store | Không hứa có vitals Play tương ứng |
| **PM-45** | iOS G24 crashes/8000 sessions | 0,300% event/session |
| **PM-46** | iOS B40 crashes/1600 sessions | 2,500% event/session |
| **PM-47** | iOS B24 unique crashed/600 active | 4,000% custom device ratio |
| **PM-48** | iOS opt-in coverage thấp | `INSUFFICIENT_EVIDENCE`, không zero |
| **PM-49** | Xcode Organizer không thấy jetsam | Device report/memory diagnostics |
| **PM-50** | iOS dSYM sai build/UUID | Không kết luận symbolicated stack |
| **PM-51** | Backend G100/10000 retryable attempts | 1% attempts, không user rate |
| **PM-52** | Backend B600/10000 retryable attempts | 6% attempts, không 600 users |
| **PM-53** | `POST` commit nhưng ACK mất | `UNKNOWN_OUTCOME`, reconcile opId |
| **PM-54** | Retry cùng opId/bodyHash | Không nhân server effects |
| **PM-55** | Server trả 409/412 conflict | Không tự mất dữ liệu/auto overwrite |
| **PM-56** | `PENDING` local draft không thấy trên web | Không gọi confirmed lost |
| **PM-57** | 6/36 draft cases có receipt | Verified committed chỉ trong 6 case được phép kiểm |
| **PM-58** | 8/36 draft cases có local PENDING | Chưa synced, không confirmed lost |
| **PM-59** | 22/36 draft cases thiếu dữ kiện | 18 public reviews +4 private, `INSUFFICIENT_EVIDENCE` |
| **PM-60** | Case account A login B | Server authz, không lộ A |
| **PM-61** | Crash trước SDK initialization | Telemetry có thể thiếu |
| **PM-62** | Feedback gửi offline sau vài giờ | Giữ event time, ingest time riêng |
| **PM-63** | Crash spike nhưng review count chưa tăng | Store visibility lag không phủ định |
| **PM-64** | Review spike nhưng crash stable | Điều tra UX/permission/a11y |
| **PM-65** | 54 scan/144 triaged | 37,5% **cases**, không devices |
| **PM-66** | 16/20 consent-linked cases match technical | 80% **linkable cases**, không recall |
| **PM-67** | 16/54 scan cases technical linked | ≈29,63% **feedback case share** |
| **PM-68** | 40/144 resolved | ≈27,78% case resolution share |
| **PM-69** | 72 investigating +32 awaiting info | 104 open cases |
| **PM-70** | 12 out-of-scope +24 dup +144 retained | Reconcile raw180 |
| **PM-71** | 5 sao review báo lỗi dữ liệu | Severity xem impact, không sentiment |
| **PM-72** | Review một sao nhưng không metadata | Không tự bịa root cause |
| **PM-73** | Support public reply hỏi OTP | Privacy/security BLOCK |
| **PM-74** | Support hướng dẫn uninstall còn PENDING | Data safety BLOCK |
| **PM-75** | User updated hotfix nhưng chưa kiểm task | Chưa `USER_CONFIRMED` |
| **PM-76** | 40 cases marked resolved bằng auto-ack | Invalid closure evidence |
| **PM-77** | Dashboard cộng 54 scan+72 crash thành126 users | Metric grain BLOCK |
| **PM-78** | Tỷ lệ giữa hai cửa sổ feedback/vitals lệch | Không tính complaint incidence |
| **PM-79** | PM-01..80 chưa chạy mà ghi PASS | QA reporting FAIL |
| **PM-80** | P0 account leak với crash ratio thấp | Hard stop, không chờ reviews |

### Quy tắc ghi trạng thái

- `NOT_RUN`: mới có test design, không có run thực.
- `PASS`: expected được kiểm trên đúng build/source/time window/consent; có evidence và reviewer.
- `FAIL`: actual sai; giữ negative assertions và phân biệt lỗi harness.
- `BLOCK`: privacy/data leak, mất draft confirmed, authz, reporting gian lận hoặc metric grain sai ảnh hưởng quyết định.
- `INSUFFICIENT_EVIDENCE`: thiếu source/telemetry/coverage/consent/window/receipt.
- `N/A`: chỉ khi test thật không áp dụng và đã ghi lý do, không tự coi là PASS.

Các mã PM ở đây giúp lập kế hoạch QA sau phát hành, **không** phải cam kết mọi app đã chạy 80 tests hoặc phần mềm thật tồn tại ở mã build minh họa.

## 42. Fixture PM-07: đối chiếu 180 phản hồi với hai nền tảng sau bản 7.2.0

### 42.1. Bối cảnh, giả định và phạm vi

Ứng dụng **Phiếu hiện trường** dành cho iPhone/iPad và Android, dùng camera quét tài liệu, lưu phiếu ngoại tuyến trong SQLite/Core Data/Room, đồng bộ với backend bằng `opId` và server receipt. Bản `7.2.0` thay đổi bộ nhớ đệm quét và khởi tạo đồng bộ; sau phát hành, đội nhận review *“app thoát”*, *“nháp biến mất”* và *“không đăng nhập được”*.

**Tất cả dữ liệu dưới đây là synthetic, cùng múi giờ Asia/Ho_Chi_Minh, UTC+7, năm 2026**. Không có telemetry từ người thật, không có Apple/Google console hoặc support system thực sự được truy xuất. Một **bản ghi phản hồi** không được đồng nhất với một người dùng.

| Tên trong fixture | Android | iOS | Phạm vi |
|---|---|---|---|
| **G — good baseline** | App `7.1.9`, `versionCode=71990` | App `7.1.9`, `CFBundleVersion=71991` | Bản trước |
| **B — affected release** | App `7.2.0`, `versionCode=72010` | App `7.2.0`, `CFBundleVersion=72011` | Bản đang được điều tra |
| **Scan issue group** | `AN-314`, crash khi cache quét rỗng trên subset devices | `IS-902`, crash khi scan metadata thiếu | Hai issues **riêng**, chưa chứng minh cùng một source line |
| **Support queue** | `PM-07` | `PM-07` | Tập hợp phản hồi, không là một kênh phân phối app |
| **Backend** | API hỗ trợ cả G và B | API hỗ trợ cả G và B | Request attempts đo riêng backend |

Cần giữ **iOS marketing/build string khác Android versionCode**. Các con số Android/iOS và kênh review/support có mức coverage khác nhau, không cộng để tính một tỷ lệ chung cho “người dùng”.

### 42.2. Hai cửa sổ kỹ thuật đủ 24 giờ

- **Baseline G:** từ **10/12/2026 09:00** đến **11/12/2026 09:00**.
- **Affected B:** từ **11/12/2026 09:00** đến **12/12/2026 09:00**.
- Các tỷ lệ Android là **mô phỏng có cùng quy tắc daily-active device-day như user-perceived Android vitals**, không phải Play Console report thật.
- Các số iOS là **mẫu thiết bị chia sẻ usage/diagnostics theo scope giả định giống Apple opt-in**, không phải toàn bộ iOS installed base.
- Backend chỉ ghi **HTTP write attempts**, không bảo đảm một attempt = một user hoặc một logical operation.

**Android G/B:**

| Cửa sổ | Unique daily active devices | Unique active devices có ≥1 perceived crash | Unique active devices có ≥1 perceived ANR |
|---|---:|---:|---:|
| G baseline24h | **4.000** | **20** | **8** |
| B affected24h | **2.400** | **72** | **24** |

Trong B Android còn có phân tầng **thiết bị model `L1` RAM thấp**:

| Tập thiết bị Android B | Active device-days | Unique perceived crash devices |
|---|---:|---:|
| **L1** | **300** | **36** |
| **Những model khác** | **2.100** | **36** |
| **Toàn bộ B** | **2.400** | **72** |

Hai nhóm model là **phân hoạch disjoint** theo fixture, nên ở đây được cộng mẫu số và crash-affected devices. **Không có** breakdown ANR theo model; đừng tự gán 24 ANRs cho L1.

**iOS G/B:** mỗi metric cùng window và cùng opt-in telemetry scope cho release tương ứng.

| Cửa sổ | Active devices có usage opt-in | Sessions | Crash events | Unique active devices có ≥1 crash (custom diagnostic) |
|---|---:|---:|---:|---:|
| G baseline24h | **2.400** | **8.000** | **24** | **12** |
| B affected24h | **600** | **1.600** | **40** | **24** |

Cần tính **hai tỷ lệ tách biệt** cho iOS:
\[
r_{\mathrm{iOS,event/session}} = 100\,\frac{\text{crash events}}{\text{sessions}},\qquad
r_{\mathrm{iOS,custom\ device}} = 100\,\frac{\text{unique crash devices}}{\text{active devices}}.
\]

Không gọi `24/600` là metric Apple chính thức hay `40/1600` là số phần trăm người bị ảnh hưởng. Hai tử số/mẫu số khác ý nghĩa.

### 42.3. Backend attempts ở hai cửa sổ kỹ thuật

| Cửa sổ | HTTP write attempts đã nhận | Attempts có HTTP timeout/retryable status theo fixture |
|---|---:|---:|
| G baseline | **10.000** | **100** |
| B affected | **10.000** | **600** |

Những trường hợp được đếm là **attempt outcomes** với quy tắc đã chốt trong fixture, không cộng đồng thời client timeout và server error của cùng một attempt. **600 lỗi không phải 600 người**, và không chứng minh 600 phiếu đã mất. Một logical `opId` có thể phát nhiều attempts; server ledger dùng idempotency để kiểm effects.

Backend chưa có dữ kiện đủ để kết luận mọi lỗi `SYNC_DELAY` của người dùng do 6% retryables; còn offline devices, authz, UI states và time-to-receipt.

### 42.4. Cửa sổ tiếp nhận phản hồi khác cửa sổ đo kỹ thuật

Feedback intake diễn ra **12/12/2026 09:00 → 13/12/2026 09:00**, là **24 giờ tiếp theo** sau cửa sổ kỹ thuật B.

| Source intake | Raw submissions | Dạng nguồn |
|---|---:|---|
| **Google Play written reviews** | **48** | Store review records; không có diagnostic token |
| **Apple App Store written reviews** | **36** | Store review records; không có diagnostic token |
| **Support tickets** | **72** | Private channel, có consent flow riêng |
| **In-app feedback submissions** | **24** | Private channel; có thể gửi trễ do offline |
| **Tổng** | **180** | **Submissions**, không unique people |

Store reviews có thể đã được developer thấy trong Console nhưng chưa public, tùy cơ chế. Một review có thể nói về lỗi hôm trước dù được nhận trong cửa sổ 12→13/12. **Không lấy 54 scan complaints / 2.400 Android active** để gọi complaint incidence: **khác platform, cửa sổ, kênh và sample**.

### 42.5. Spam/out-of-scope và duplicate có bằng chứng

Chỉ **private channels** trong fixture có case IDs/submission IDs và quyền tương ứng để dedupe; **không** nối reviews của Store vào support cases.

| Source | Raw | Excluded spam/out-of-scope | Duplicate submissions có cùng private source ID | Retained for triage |
|---|---:|---:|---:|---:|
| Google Play reviews | 48 | 0 | 0 | **48** |
| App Store reviews | 36 | 0 | 0 | **36** |
| Support tickets | 72 | **12** | **12** | **48** |
| In-app submissions | 24 | 0 | **12** | **12** |
| **Tổng** | **180** | **12** | **24** | **144** |

- 12 excluded support entries là **spam/out-of-scope đã có audit**, không phải 12 tickets “rating thấp” bị xóa.
- 12 duplicate support và 12 duplicate in-app là **retries/duplicate submissions có stable private IDs**, không phải thuật toán đoán người qua nội dung giống nhau.
- 48 Play +36 App Store reviews đều giữ nguyên vì không có cơ sở join/dedupe cross-source.
- **144 = 180−12−24** là số **triaged feedback records**, **không khẳng định 144 unique people**.

### 42.6. Primary category theo source sau triage

**Mỗi retained record được gán đúng một primary symptom** theo taxonomy, không đồng nghĩa xác định root cause.

| Source retained | `SCAN_CRASH` | `DRAFT_PENDING_QUESTION` | `AUTH_TIMEOUT` | `SYNC_DELAY` | `OTHER` | Row total |
|---|---:|---:|---:|---:|---:|---:|
| **Google Play reviews** | **20** | **10** | **8** | **6** | **4** | **48** |
| **App Store reviews** | **14** | **8** | **6** | **4** | **4** | **36** |
| **Support retained** | **16** | **14** | **8** | **6** | **4** | **48** |
| **In-app retained** | **4** | **4** | **2** | **2** | **0** | **12** |
| **Total** | **54** | **36** | **24** | **18** | **12** | **144** |

Phân biệt:
- **54 scan complaints** là 54 triaged records, không phải 54 distinct devices, không là 54 crash events.
- **36 pending questions** nói phiếu chưa xuất hiện ở nơi mong đợi, **không** mặc nhiên là 36 lost drafts.
- **24 auth timeout** có thể liên quan server/network/session/UI, chưa kết luận root cause.
- **18 sync delay** có thể liên quan retryable write attempt spike nhưng cần xác minh.
- `OTHER` có thể gồm UX/accessibility/permissions; phải kiểm severity, không đặt mặc định P3.

### 42.7. Mã đồng ý chẩn đoán: chỉ 20 scan cases được phép liên kết

Trong số **54 SCAN_CRASH retained cases**:
- **34** thuộc **Google Play/App Store written reviews** (20+14), không có diagnostic token; **không** nối với individual crash traces.
- **20** thuộc **private Support/In-app cases** (16+4), có quyền/consent token **được cung cấp độc lập trong fixture**.
- Trong 20 private scan cases có consent: **12** match Android `AN-314` diagnostic cluster; **4** match iOS `IS-902`; **4** không thấy matching crash trace ở đúng scope/window.
- **16 verified case-to-trace matches** là **cases**, không phải 16 unique crashed devices; mỗi issue cluster vẫn cần reproducer E3.
- 4 no-match cases **không** bị gọi false reports; có thể là jetsam, hang, crash-before-SDK, incorrect window hoặc tình huống UI khác.
- Không biết 34 public reviews có trùng người với 20 private cases hay không, và **không được cố match bằng nickname/IP/time**.

**Có thể tính:** 20/54 ≈37,037% scan triaged records có authorized case-level diagnostic opportunity; 16/20 =80% trong **consent-linkable cases** match được technical cluster; 16/54≈29,630% trong **mọi scan triaged records** có liên kết xác minh. **Không gọi 80% là “crash detection sensitivity toàn bộ người dùng”.**

### 42.8. Kiểm dữ liệu trong 36 trường hợp hỏi về bản nháp

Trong 36 `DRAFT_PENDING_QUESTION`:
- **18** đến từ public Store reviews (Play10 + AppStore8), **không có mã hỗ trợ** nên chưa được xem private DB/backend.
- **18** thuộc private cases (Support14 +In-app4); chỉ các case này có workflow xác minh dữ liệu theo consent/quyền.
- Trong 18 private cases: **6** đã tìm thấy server receipt cho business operation đúng account và revision; **8** có local draft/outbox `PENDING` và chưa thấy server receipt; **4** thiếu bằng chứng an toàn/consent để xác định.
- Cộng toàn bộ: **6 receipt-confirmed +8 local-pending-confirmed +22 insufficient evidence (18 public +4 private) =36**.
- **Không có confirmed lost draft trong những case đã xác minh đủ ở fixture**, nhưng 22 thiếu evidence **không được tính thành không có data loss**.

Phản hồi đúng:
- Với 6 receipt-confirmed, kiểm vì sao UI read model hoặc account không hiển thị; server lưu chưa đồng nghĩa UI hiển thị đúng.
- Với 8 PENDING, nói **“đã lưu trên thiết bị, đang chờ đồng bộ”**, tránh uninstall/clear storage.
- Với 22 thiếu evidence, hướng user tới kênh private phù hợp; không buộc cung cấp phiếu/OTP và không kết luận “hệ thống đã xóa”.
- Nếu xuất hiện một lost draft được xác nhận, chuyển P0/P1 theo impact **ngay**, không cộng nó thành một `HTTP_ERROR`.

### 42.9. Tình trạng 144 triaged cases ở thời điểm kết luận

Snapshot **15/12/2026 13:00 UTC+7**:

| Case state | Count | Diễn giải |
|---|---:|---|
| **RESOLVED** | **40** | Có outcome/owner theo case-specific closure; không chứng minh mọi app bug đã fix |
| **INVESTIGATING** | **72** | Đang xác minh root cause hoặc thử giải pháp |
| **AWAITING_USER_INFO** | **32** | Chờ thông tin *không nhạy cảm* hoặc đồng ý diagnostics |
| **Tổng** | **144** | Các trạng thái **disjoint** trong snapshot |

**Open cases = 72+32=104**. Tỷ lệ case-specific resolved = 40/144 ≈27,778%. Không có thông tin đủ để nói tất cả **54 scan** đã giải quyết, hoặc mọi 40 case resolved đều thuộc một symptom. Trạng thái tiếp nhận không phản ánh người dùng đã update hotfix: **fixture chưa khẳng định hotfix production nào đã được phát**.

### 42.10. Root cause và quyết định tạm thời trong fixture

Kỹ thuật nhận:
- Android stack group `AN-314` tăng trên **low-RAM model L1** khi scanner cache empty; QA đã tạo reproducer trên đúng build B, không chỉ từ text review.
- iOS stack group `IS-902` cho scanner metadata unavailable; cần test iOS independently và giữ đúng dSYM/build.
- Backend retryable attempt rate tăng, nhưng không tự kết luận là **nguyên nhân duy nhất** của 18 sync-delay complaints.
- Support đã kiểm 6 receipt-confirmed, 8 local PENDING; data incident chưa được tuyên “zero risk” vì 22 cases chưa có evidence.
- Incident Commander đánh giá **P1 scan availability** theo tiêu chí nội bộ, Android/iOS leads và Support có owner; Security/Data vẫn kiểm hard stop nếu xuất hiện lost data/cross-account leak.
- Feature `scan_advanced` có thể được tắt ở app nếu **fallback đã có sẵn và đã qua QA**; server phải giữ authz/opId/receipts. Fixture **không cho số ACK áp dụng flag**, nên không tuyên mọi thiết bị đã nhận.
- **Chưa có** dữ kiện version hotfix đã được App Store/Play duyệt/phát cho mọi user, và **không** gắn 40 resolved cases thành release success.

Mục tiêu điều phối là tìm và theo dõi **nhóm người vẫn chịu ảnh hưởng**, không chỉ giảm số review tiêu cực.

## 43. Timeline T0–T23: từ technical signal đến user follow-up

Các mốc thuộc **fixture PM-07**, UTC+7. Hai cửa sổ **đo kỹ thuật** và **nhận phản hồi** cố ý nối tiếp nhau, không trùng toàn bộ; đây là lý do quan trọng **không tính feedback incidence trên active-device denominator của cửa sổ trước**.

| Mốc | Thời điểm | Chứng cứ hoặc bước thực hiện |
|---|---|---|
| **T0** | **10/12 09:00** | Bắt đầu 24h baseline G Android/iOS/backend; ghi version G và telemetry coverage. |
| **T1** | **11/12 09:00** | Kết thúc baseline G; B7.2.0 vào tập đo 24h kế tiếp. G Android4.000 active/20 crash/8 ANR; G iOS2.400 opt-in active/8.000 sessions/24 events/12 unique crashed; backend10.000 attempts/100 retryable. |
| **T2** | **12/12 09:00** | Kết thúc 24h B: Android2.400 active/72 crash/24 ANR; iOS600 opt-in active/1.600 sessions/40 crash events/24 unique crashed; backend10.000 attempts/600 retryable. **Mở cửa sổ intake feedback**. |
| **T3** | **12/12 09:05** | SRE báo Android B crash3%/ANR1% và iOS40/1.600=2,5% events/session; Incident Commander lập P1 scan availability, Security/Data xem xét độc lập. |
| **T4** | **12/12 09:10** | Giao Support Lead, Android/iOS Lead, Backend, QA, SRE; xác nhận đúng version/build và không dùng review nickname để nối crash user. |
| **T5** | **12/12 09:15** | Hỗ trợ mở đường báo lỗi ngoài app cho người crash trước UI; không yêu cầu screenshot/OTP trong public reply. |
| **T6** | **12/12 10:00** | Play Console bắt đầu ghi nhận review theo nguồn; nhắc **public reviews có thể trễ** so thời điểm developer intake. |
| **T7** | **12/12 10:30** | App Store reviews được lọc theo version/vùng; mọi join tới backend private records đều **tắt** khi thiếu consent token. |
| **T8** | **12/12 11:00** | Private support/in-app intake áp dụng stable submission ID và diagnostic opt-in riêng, không ép người dùng gửi dữ liệu nhạy cảm. |
| **T9** | **12/12 12:00** | Android thấy cluster `AN-314` đặc biệt ở low-RAM model L1, 36 crash-affected/300 active; yêu cầu QA reproducer. |
| **T10** | **12/12 14:00** | iOS phân nhóm `IS-902` theo đúng build/dSYM và kiểm jetsam/watchdog; không coi số crash events là unique devices. |
| **T11** | **12/12 17:00** | Backend cho biết retryable attempts B600/10.000, tăng so G100/10.000; không kết luận 600 lost drafts. |
| **T12** | **13/12 09:00** | Cửa sổ intake24h hoàn tất: **180 raw submissions** = Play48 + App Store36 + Support72 + In-app24. |
| **T13** | **13/12 09:30** | Từ Support72 loại **12 spam/out-of-scope có audit**; không loại review xấu vì sao thấp. |
| **T14** | **13/12 10:00** | Dedupe **12 Support và12 In-app** theo private stable IDs; giữ Store reviews nguyên. **144 triaged records**. |
| **T15** | **13/12 10:30** | Primary category tổng kết: **54 scan /36 draft /24 auth /18 sync /12 other**, cộng đúng144. |
| **T16** | **13/12 11:00** | Có **20 private SCAN_CRASH cases** đồng ý gửi diagnostic token; 34 Store reviews chỉ có aggregate metadata. |
| **T17** | **13/12 11:30** | Trong 20 linkable: **12 Android AN-314**, **4 iOS IS-902**, **4 chưa match trace**; chưa suy 16 unique users. |
| **T18** | **13/12 12:00** | 36 DRAFT_PENDING_QUESTION: **6 receipt**, **8 PENDING**, **22 thiếu evidence**; không có confirmed lost draft trong phần đã kiểm đủ. |
| **T19** | **13/12 13:00** | Android/Backend review cùng version/window; báo tỷ lệ bằng mẫu số riêng, xác nhận L1 12% crash và 6% backend retryable attempt. |
| **T20** | **14/12 09:00** | QA có reproducer riêng cho Android empty scan cache và iOS missing metadata trong fixture; Android/iOS chưa được phép suy “cùng một bug” chỉ từ label SCAN. |
| **T21** | **14/12 12:00** | Support gửi meaningful update cho nhóm được liên hệ hợp lệ; không xác nhận hotfix available khi chưa có provider state. |
| **T22** | **15/12 09:00** | SRE đánh dấu technical/feedback source windows đã rõ; tiếp tục quan sát Store review/publication lag, SDK missingness và data outbox. |
| **T23** | **15/12 13:00** | Snapshot case states **40 RESOLVED, 72 INVESTIGATING, 32 AWAITING_USER_INFO**; **104 open**, P1 điều tra/mitigation còn owner, không có bằng chứng đã phục hồi mọi máy B. |

### Không được đánh đồng các mốc

- T2 là **kết thúc cửa sổ technical B**; T12 mới **kết thúc cửa sổ feedback**. 54 scan feedback là report trong cửa sổ sau, từ cả Android/iOS, không lấy 2.400 Android active làm denominator.
- T17 là **case→trace link**, không phải việc nhà cung cấp đã xác nhận 16 unique crashed devices hay 16 new crash events.
- T18 “không có confirmed loss trong những trường hợp đã đủ chứng cứ” không bao hàm 22 unknown an toàn.
- T20 có reproducer/QA theo fixture; **không** khẳng định đã có hotfix được phát App Store/Play.
- T23 `RESOLVED=40` là case state có documented outcome, không là 40 users đã cài H, không là 40 issues/root causes riêng biệt.

## 44. Bài thực hành: 40 câu hỏi đối soát phản hồi PM-07

**Hướng dẫn:** Chỉ dùng dữ kiện mục 42–43 và định nghĩa mục 1–41. Ghi **mẫu số, đơn vị, version, window và `as_of`** trong lời giải. Không tự bịa số người duy nhất, phạm vi opt-in hoặc việc phát hành hotfix. Phần 45 là lời giải để tự đối chiếu.

### A. Nguồn, triage và phân loại (câu 1–10)

1. Kể bốn nguồn intake, số **raw submissions** từng nguồn và tổng số.
2. Trình bày các bước từ **180 raw** tới **144 triaged**, nêu nguyên tắc dedupe không xâm phạm privacy.
3. Trong 180 raw, 12 out-of-scope, 24 duplicates và 144 retained chiếm từng tỷ lệ bao nhiêu %?
4. Sau triage, từng source còn bao nhiêu records và đóng góp bao nhiêu % trong 144?
5. Chứng minh bảng primary category có **144 records**, cả cộng hàng và cộng cột.
6. Tính tỷ lệ `SCAN_CRASH=54`, `DRAFT_PENDING=36`, `AUTH_TIMEOUT=24`, `SYNC_DELAY=18`, `OTHER=12` trong tổng144.
7. Vì sao 54 scan cases không thể được gọi là 54 users đã crash?
8. Vì sao **12 duplicate support,12 duplicate in-app** có thể được loại, nhưng không được tự hợp nhất 20 review có cùng câu chữ?
9. Nếu Google Play review chưa công khai trong 24h đầu, có thể kết luận không ai báo lỗi không? Developer có thể xem/trả lời như thế nào?
10. Tại sao rating prompt StoreKit/Play In-App Review không thay thế đường **Gửi báo lỗi** và không được hỏi trước “Bạn có thích app không?”?

### B. Android/iOS/backend kỹ thuật (câu 11–20)

11. Tính perceived crash/ANR rates Android G baseline trên 4.000 active device-days.
12. Tính perceived crash/ANR rates Android B trên 2.400 active device-days.
13. Android B tăng gấp bao nhiêu lần G ở crash rate và ANR rate, theo **số học mô tả**?
14. Tính crash rates của L1 model và other models; tập L1 có vượt Play per-model 8% không?
15. B overall Android có vượt các Play thresholds 1,09% perceived crash và0,47% perceived ANR không? Có kết luận mọi account bị lỗi không?
16. Tính iOS G và B **crash events/sessions**; so chênh lệch thô giữa hai windows.
17. Tính iOS G và B **custom unique crashed devices/active opt-in devices**, chỉ ra khác iOS event/session.
18. Vì sao không cộng 72 Android crash devices với 40 iOS crash events thành112 users? Nếu một thiết bị vừa crash vừa ANR thì sao?
19. Tính backend G/B retryable attempt rate và factor change; vì sao không là % users không đồng bộ?
20. Một HTTP write timeout có đủ kết luận server chưa commit không? Nêu `opId`, receipt, `PENDING`, `UNKNOWN_OUTCOME` và `ACKED`.

### C. Tương quan có quyền và bản nháp (câu 21–30)

21. Trong 54 scan cases có bao nhiêu private consent-linkable và bao nhiêu public Store reviews không join? Tính tỷ lệ linkable trong54.
22. Trong 20 linkable scan cases có bao nhiêu match Android, iOS và no-match? Tính **match share trong20**.
23. Có bao nhiêu scan feedback cases có trace match trong toàn54 và tỷ lệ? Vì sao không gọi tỷ lệ này là crash detection sensitivity?
24. Có thể nối Store review nickname với Crashlytics app instance hoặc account ID chỉ từ thời gian và device model không?
25. Chia 36 DRAFT_PENDING cases thành receipt-confirmed, local PENDING, unknown theo fixture; tách public/private.
26. Vì sao **8 PENDING** chưa chứng minh data loss? Người dùng nên được hướng dẫn điều gì?
27. Vì sao **6 receipt-confirmed** vẫn có thể gặp “không thấy phiếu”? Bằng chứng nào cần tiếp?
28. Mô tả bằng chứng E0→E5 và vì sao token match E2 không đồng nghĩa root cause E3.
29. Một người đã đồng ý diagnostics nhưng sau đó rút consent; hệ thống nên ngăn điều gì?
30. Vì sao có 4 private scan cases không match crash mà vẫn phải giữ `INVESTIGATING`/`UNKNOWN`, không gọi false reports?

### D. Hỗ trợ, severity, timeline và quyết định (câu 31–40)

31. Trình bày 8–10 bước từ alert technical B, intake feedback, privacy-safe triage, trace correlation, reproducer, user follow-up.
32. Soạn 5–7 câu trả lời công khai cho review *“Quét offline bị thoát, phiếu có thể mất”*; tránh yêu cầu OTP/uninstall hoặc hứa fix chưa phát.
33. Khi người dùng xác nhận mất bản nháp quan trọng hoặc lộ tài khoản khác, có đợi rating giảm/crash threshold vượt không?
34. Vì sao `PLAY_PUBLICATION_DATE` khác `REVIEW_SUBMITTED_AT` và `SDK_EVENT_TIME`? Nêu ví dụ.
35. Lập bảng `SOURCE`, `METRIC`, `UNIT`, `WINDOW`, `VERSION`, `AS_OF` cho ít nhất bốn metrics trong fixture.
36. Chọn ít nhất **16 mã PM-xx** để thực sự chạy kiểm thử, bao phủ Store, privacy join, Android/iOS metric, backend data và case closure.
37. Phân biệt `ACKNOWLEDGED`, `MITIGATED`, `FIX_AVAILABLE`, `USER_CONFIRMED` và `RESOLVED`; có thể đóng ticket ngay sau auto-ack không?
38. Tại T23 tính số **open cases**, resolved share và waiting-info share. Có bằng chứng 40 users đã nhận hotfix không?
39. Viết RCA/incident memo gồm root cause evidence, cohort rates, 180→144, 20 consent-linked, 36 draft cases và next owners.
40. Kết luận ở T23: điều gì xác minh được, điều gì vẫn **UNKNOWN**, hành động nào cần tiếp trước khi tuyên mọi user đã phục hồi?

### Bài nộp tối thiểu

- Bảng 180 raw→144 triaged, có **source×primary category** và audit của 12 excluded/24 duplicate.
- Bảng **Android G/B**, L1/other models, **iOS G/B** với đúng hai metrics, backend attempts với riêng denominator.
- Bảng 54 scan: 34 public không join, 20 private có consent → 12 Android/4 iOS/4 no-match.
- Bảng 36 draft: 6 receipt,8 pending,22 unknown (18 public +4 private).
- Timeline T0–T23 với event vs intake windows và as-of.
- Ít nhất 16 test cases PM-xx có expected/actual hoặc `NOT_RUN`.
- Một mẫu public review reply và private case note không tiết lộ PII.
- Incident board nêu owner, priority, `40 RESOLVED/72 INVESTIGATING/32 AWAITING_USER_INFO`, kênh follow-up.

## 45. Đáp án tự đối chiếu: tính đúng đơn vị và thừa nhận dữ liệu chưa biết

<details>
<summary>Mở đáp án 40 câu PM-07 sau khi tự lập bảng và tính toán</summary>

### 45.1. Nguồn phản hồi, loại trùng và taxonomy (câu 1–10)

**1.** Bốn nguồn raw submissions: Google Play reviews **48**, App Store reviews **36**, support tickets **72**, in-app submissions **24**. Tổng `48+36+72+24=180` **submissions**, không phải 180 unique affected users.

**2.** Support72 loại **12 out-of-scope/spam có audit** và **12 duplicates cùng private source ID** → retained48. In-app24 loại **12 duplicates cùng private submission ID** → retained12. Store48+36 giữ nguyên. Tổng retained `48+36+48+12=144`; tức `180−12−24=144`. Không gán Store review và support message là cùng user chỉ từ tên hoặc nội dung giống.

**3.** Trong 180 raw:
- Excluded `12/180×100 ≈6,667%`.
- Duplicates `24/180×100 ≈13,333%`.
- Retained `144/180×100 =80,000%`.
Tổng6,667+13,333+80≈100%, sai số chỉ do làm tròn.

**4.** Sau triage:

| Source | Retained | Tỷ trọng trong144 |
|---|---:|---:|
| Google Play | 48 | **33,333%** |
| App Store | 36 | **25,000%** |
| Support | 48 | **33,333%** |
| In-app | 12 | **8,333%** |
| **Tổng** | **144** | ≈100% |

**5.** Cộng theo hàng `48+36+48+12=144`; cộng category theo cột:
- Scan `20+14+16+4=54`.
- Pending drafts `10+8+14+4=36`.
- Login `8+6+8+2=24`.
- Sync `6+4+6+2=18`.
- Other `4+4+4+0=12`.
Và `54+36+24+18+12=144`. Mỗi retained record **đúng một primary category**.

**6.** Trong 144 triaged records:
\[
SCAN=54/144=\mathbf{37,500\%},\quad
DRAFT=36/144=\mathbf{25,000\%},
\]
\[
AUTH=24/144\approx\mathbf{16,667\%},\quad
SYNC=18/144=\mathbf{12,500\%},
\]
\[
OTHER=12/144\approx\mathbf{8,333\%}.
\]

**7.** 54 là số **feedback records** sau dedup private scope, không bảo đảm 54 người, 54 thiết bị hay 54 crash events. Một user có thể report nhiều nguồn; Store và private không được nối theo nickname. Review thiếu telemetry không có nghĩa người dùng không gặp crash.

**8.** Support/in-app có stable private submission IDs và scope cho phép để nhận diện retry/duplicate. Hai Store reviews cùng chữ có thể là hai người khác hoặc cùng người nhưng **không có join evidence/privacy basis**. Không dùng IP/time/username để ép hợp nhất.

**9.** Không. Google Play thường giữ public ratings/reviews mới khoảng24h chống lạm dụng, developer vẫn có thể thấy/đáp nếu quyền cho phép. Review trong Console chưa public không có nghĩa không có user báo lỗi; ingestion/review publication time phải tách.

**10.** Rating API không phải bug report flow. Play review dialog có quota, không bảo đảm show; không hỏi “Có thích app không?” hay gate 5 sao. StoreKit iOS có giới hạn tối đa3 yêu cầu/365 ngày theo điều kiện hệ thống và có thể không hiện. Phải cung cấp **feedback/support flow riêng** có thể dùng ngay cả khi không muốn đánh giá Store.

### 45.2. Android, iOS và backend: các rate không có chung mẫu số (câu 11–20)

**11.** Android baseline G:
\[
crash_G=20/4000×100=\mathbf{0,500\%},\quad
ANR_G=8/4000×100=\mathbf{0,200\%}.
\]

**12.** Android affected B:
\[
crash_B=72/2400×100=\mathbf{3,000\%},\quad
ANR_B=24/2400×100=\mathbf{1,000\%}.
\]

**13.** So tỷ lệ thô, `3%/0,5%=6×` crash và `1%/0,2%=5×` ANR. Đây là **mô tả khác biệt giữa G/B 24h cohorts**, không tự chứng minh toàn bộ thay đổi do release B: hardware mix, feature exposure và reporting coverage có thể khác.

**14.** Model L1 `36/300×100=12%`. Other models `36/2100×100≈1,714%`. Tổng đúng `36+36=72` và `300+2100=2400`. L1 **12%≥8%** vượt Google Play per-device-model reference threshold, nếu đây là cùng metric/scope Play user-perceived. Có thể nói tỷ lệ L1 so other khoảng **7 lần** (`12%÷(36/2100×100)=7`) nhưng không biết vì sao bằng chỉ từ tỷ lệ.

**15.** Android B perceived crash3% **≥1,09%** và ANR1% **≥0,47%**; cả hai cao hơn các ngưỡng Google Play tham chiếu (đối với đúng metric của Play). Không nghĩa mọi account bị lỗi; 72 unique crash-affected device-days trong 2.400 active, và những devices còn lại có thể gặp vấn đề không phải crash.

**16.** iOS **events/session**:
\[
iOS_G=24/8000×100=\mathbf{0,300\%},\quad
iOS_B=40/1600×100=\mathbf{2,500\%}.
\]
Tỷ số thô `2,5/0,3≈8,333×`; đây là events per sessions trong **opt-in scopes**, không phải phần trăm users iOS bị crash.

**17.** iOS **custom unique crashed device ratio**:
\[
iOS_G=12/2400×100=\mathbf{0,500\%},\quad
iOS_B=24/600×100=\mathbf{4,000\%}.
\]
Tỷ số thô 8×. Cùng B iOS, **2,5% events/session khác 4% unique device ratio** vì crash events ≠ distinct devices và sessions ≠ active devices. Không nhầm `24` unique với `40` events.

**18.** `72 Android affected devices` là unique active device-days ở một nền tảng; `40 iOS crash events` là sự kiện trên nền tảng khác. `72+40=112` là tổng **hai đơn vị không đồng nhất**, không là 112 users. Một Android device vừa crash vừa ANR có thể thuộc cả hai tử số 72 và24; không cộng thành96 unique impacted devices.

**19.** Backend:
\[
retryable_G=100/10000×100=\mathbf{1,000\%};
\quad retryable_B=600/10000×100=\mathbf{6,000\%}.
\]
Tỷ số thô6×. Denominator là **HTTP write attempts**, không phải users, unique operations, drafts hay sessions. Một operation retry có thể tạo nhiều attempts, và server có thể đã commit.

**20.** Một timeout/mất ACK không chứng minh server chưa commit. Giữ `opId` ổn định, kiểm server idempotency ledger/receipt. `PENDING` là local chưa xác nhận; `UNKNOWN_OUTCOME` khi request có thể tới server nhưng không rõ kết quả; chỉ `ACKED` sau khi xác nhận server receipt đúng account/revision. Không replay bằng opId mới nếu có thể tạo duplicate business effect.

### 45.3. Quyền nối dữ liệu và 36 bản nháp (câu 21–30)

**21.** Trong54 SCAN cases, private linkable = Support16+In-app4=**20**; public no-link = Play20+AppStore14=**34**. Linkable fraction `20/54×100≈37,037%`. Không gắn 34 public reviews thành giả hay organic.

**22.** Trong20 private consent-linked: Android `AN-314` **12**, iOS `IS-902` **4**, no matching trace **4**. Matched technical `12+4=16`, `16/20×100=80%`; no-match `4/20=20%`. Đây là tỷ lệ **case token matching trong tập đã đồng ý**, không phải crash-report SDK coverage của toàn app.

**23.** Trên54 SCAN complaints, 16 có verified technical trace linkage: `16/54×100≈29,630%`. Không gọi 29,630% là crash detection sensitivity, vì cohort review tự chọn, thiếu consent ở34 cases, missing telemetry, event types và platform sample khác nhau.

**24.** Không. Review nickname/time/model không phải consent-based one-to-one join key. Không fingerprint, hashed email hoặc ghép account từ dữ liệu công khai; cần đường user-initiated support và token scope/TTL khi phù hợp.

**25.** Trong36 DRAFT_PENDING:
- Public reviews: Play10+AppStore8 = **18**, no authorized private data match.
- Private: Support14+In-app4 = **18**; trong số này **6 có receipt**, **8 local PENDING**, **4 thiếu evidence**.
- Toàn36: **6 receipt**, **8 pending**, **22 unknown** (`18 public+4 private`).

Các tỷ lệ trong36: receipt `6/36≈16,667%`; pending `8/36≈22,222%`; unknown `22/36≈61,111%`. Không gắn 22 unknown thành lost hay safe.

**26.** 8 PENDING nghĩa dữ liệu còn local theo bằng chứng, chưa có xác nhận sync; không tự bằng mất. Support phải **không khuyên uninstall/xóa app data**, giải thích “đã lưu trên thiết bị, đang chờ đồng bộ”, kiểm network/auth/retry khi có quyền.

**27.** 6 cases có receipt nghĩa mutation server đúng account/revision đã commit, nhưng UI có thể cache cũ, không refresh, filter sai hoặc user đổi account. Cần kiểm read model/server owner, view query/revision, account scope và UI state, không gửi raw phiếu ra public review.

**28.** E0 review lời kể; E1 khớp aggregate cohort metadata; E2 support-consented token match trace; E3 có repro/stack/root cause test; E4 fix/regression/provider state/metrics; E5 user outcome confirmed. E2 **chứng minh một liên hệ với trace**, chưa chứng minh mọi case cùng root cause hoặc user đã hết lỗi.

**29.** Khi consent revoked/TTL hết, chặn reuse token, unauthorized joins, tiếp tục tracking với token hoặc dựng identifier thay thế. Áp quy trình retention/deletion có audit theo luật/policy, tách legal hold nếu áp dụng.

**30.** 4 no-match có thể do app crash trước SDK, jetsam/watchdog, upload lag, wrong event window, bug UI không tạo crash hoặc thiết bị offline. Giữ `NO_MATCH_FOUND` và kế hoạch repro/diagnostic an toàn; không gắn `FALSE_REPORT` từ việc thiếu telemetry.

### 45.4. Hỗ trợ, timeline, quyết định và thông tin trung thực (câu 31–40)

**31.** Trình tự hợp lý: (1) alert B crash/ANR/backend metric, (2) chốt version/time scope, (3) P1 triage/P0 hard stops, (4) nhận reviews/tickets/in-app với privacy, (5) loại spam/dedupe hợp lệ, (6) phân loại primary symptom, (7) chỉ match private consent tokens, (8) stack/reproducer iOS/Android riêng, (9) kiểm draft receipts/account scope, (10) đề xuất containment/fix, (11) public/private follow-up, (12) đo lại và chỉ close theo bằng chứng. Không bắt buộc phải cùng lúc/hết trong một ngày.

**32.** Public reply mẫu:

> Cảm ơn bạn đã phản ánh việc ứng dụng thoát khi mở Quét ngoại tuyến. Chúng tôi đang kiểm tra sự cố theo phiên bản và dòng thiết bị, đồng thời xem xét trạng thái các phiếu chưa đồng bộ. Nếu còn bản nháp lưu trên máy, vui lòng **chưa gỡ ứng dụng hoặc xóa dữ liệu**. Bạn có thể liên hệ hỗ trợ qua thông tin chính thức trên trang ứng dụng và cung cấp phiên bản app/OS, không cần gửi nội dung phiếu, OTP hoặc mật khẩu. Chúng tôi sẽ cập nhật khi có kết quả được xác minh và bản sửa thực sự khả dụng. Nếu ứng dụng không mở được, kênh hỗ trợ ngoài app vẫn tiếp nhận trường hợp của bạn.

**33.** Không. Confirmed loss of unique offline data/cross-account disclosure là hard blocker, cần Security/Data/Incident Command ngay, không chờ một ngưỡng crash hoặc review volume.

**34.** `REVIEW_SUBMITTED_AT` là user gửi rating/review; `PLAY_PUBLICATION_DATE` có thể muộn vì Google giữ review mới khoảng24h, và `SDK_EVENT_TIME` là thời điểm lỗi xảy ra trên thiết bị có thể trước feedback nhiều giờ. Ví dụ lỗi B lúc 11/12 16:00, review gửi 12/12 10:00, public13/12 10:00; không ghi bug phát sinh ngày13/12 do publication.

**35.** Bảng ví dụ:

| Source | Metric | Unit | Window | Version | `as_of` |
|---|---|---|---|---|---|
| Play vitals-like fixture | User-perceived crash rate | device-days affected/active | 11/12 09→12/12 09 | Android B72010 | 15/12 13:00 UTC+7 |
| App Analytics-like fixture | Crash events per session | events/sessions | 11/12 09→12/12 09 | iOS B72011 | 15/12 13:00 |
| Backend | Retryable write attempt rate | attempts/attempts | 11/12 09→12/12 09 | G/B compatible API, impacted B window | 15/12 13:00 |
| Feedback intake | SCAN_CRASH case fraction | triaged cases/cases | 12/12 09→13/12 09 | Reviews may have unknown build | 15/12 13:00 |
| Support | Open case count | records | snapshot | Mixed versions/channels | 15/12 13:00 |

**36.** Có thể lập **20 test cases** để chạy thật, ví dụ `PM-01,PM-05,PM-07,PM-11,PM-17,PM-18,PM-22,PM-27,PM-31,PM-33,PM-36,PM-38,PM-39,PM-46,PM-49,PM-53,PM-58,PM-59,PM-76,PM-80`. Đây là **20** được đề xuất, nhiều hơn tối thiểu16; case chưa thực thi phải `NOT_RUN`. Nếu sản phẩm thật có thêm P0, ưu tiên Security/Data negative cases trước.

**37.** `ACKNOWLEDGED`: đã tiếp nhận; `MITIGATED`: giảm tác động với workaround có evidence; `FIX_AVAILABLE`: bản sửa đã hiện trên đúng Store/track; `USER_CONFIRMED`: người dùng/đường nghiệp vụ phục hồi; `RESOLVED`: case đã đạt closure policy có audit. Auto-ack chỉ đáp **đã nhận**, **không** đủ đóng ticket.

**38.** T23: open `72+32=104`. Resolved fraction `40/144×100≈27,778%`; awaiting-user-info `32/144≈22,222%`; investigating `72/144=50%`; open `104/144≈72,222%`. **Không** có dữ kiện 40 users đã nhận hotfix; 40 là cases resolved theo documented outcomes.

**39.** RCA/incident memo mẫu:

> `PM-07` — Sau release B7.2.0, Android user-perceived crash3%/ANR1% trên2.400 active device-days; L1 model12% crash; iOS opt-in 40 crash events/1.600 sessions=2,5%. Backend retryable write attempt ratio6%/10.000 attempts so baseline1%.  
> Feedback intake cửa sổ kế tiếp nhận180 submissions; loại12 out-of-scope và24 private duplicates đúng audit →144 triaged. Category54 scan/36 draft/24 auth/18 sync/12 other.  
> Trong20 private scan cases đồng ý diagnostics, 12 match Android AN-314,4 match iOS IS-902,4 no-match; 34 Store scan reviews không được join. QA repro scan issues trên hai nền tảng theo preconditions riêng, không tuyên chúng cùng root cause.  
> Về drafts,6 có server receipt,8 còn local PENDING,22 thiếu evidence; không có confirmed loss từ phần được xác minh nhưng không tuyên zero risk production.  
> Incident Commander giữ P1, Android/iOS Leads phụ trách fix và regression, Backend/Data kiểm opId/receipt, Security kiểm privacy, SRE theo dõi metric lag, Support duy trì104 open cases. Không có chứng cứ hotfix đã được Store duyệt hay mọi user hồi phục.

**40.** Xác minh được: số feedback180→144, category totals, hai metrics Android/iOS đúng cửa sổ, backend attempts, 16 trace-linked private cases, 6 receipts/8 pending/22 unknown, 40 resolved/104 open theo case process. Vẫn **UNKNOWN**: số unique people across sources, 34 public review trace identity, trạng thái thực của 22 draft cases, coverage người crash offline, root cause của mọi auth/sync complaint, hotfix Store availability/uptake. Cần tiếp tục repro/fix verification, privacy-safe support, receipt investigation, data completeness và case-specific closure; không tuyên mọi user đã phục hồi.

### 45.5. Bảng đáp số cuối cho người tự kiểm

| Đại lượng | Đáp số | Đơn vị/giới hạn |
|---|---:|---|
| Raw feedback submissions | **180** | Store48+36, private72+24 |
| Excluded out-of-scope | **12** | Support source có audit |
| Duplicate deliveries | **24** | Private support12/in-app12 |
| Triaged records | **144** | Không unique people |
| SCAN/DRAFT/AUTH/SYNC/OTHER | **54/36/24/18/12** | One primary category/record |
| Android G crash/ANR | **0,5% /0,2%** | G 4.000 active device-days |
| Android B crash/ANR | **3% /1%** | B 2.400 active device-days |
| Android L1 crash | **12%** | 36/300; other models36/2.100≈1,714% |
| iOS G events/session | **0,3%** | 24/8.000 sessions |
| iOS B events/session | **2,5%** | 40/1.600 sessions |
| iOS G/B custom unique devices | **0,5% /4%** | 12/2.400 và24/600 opt-in |
| Backend G/B retryable | **1% /6%** | HTTP write attempts |
| Scan consent-linkable | **20/54≈37,037%** | Feedback cases, not devices |
| Technical case matches | **16/20=80%** | 12 Android,4 iOS,4 no-match |
| Draft receipt/pending/unknown | **6/8/22** | Case status, not lost count |
| Resolved/investigating/awaiting | **40/72/32** | Case state snapshot |
| Open cases | **104** | 72+32, not unique users |

</details>

## 46. Kotlin: reducer triage và đối chiếu diagnostic theo quyền

Một policy evaluator nhỏ, **không kết nối Store hay backend thật**. `OpaqueToken` chỉ là token giả định có TTL và consent; trong production token phải sinh bằng CSPRNG, lưu an toàn, hạn chế thử đoán và chỉ có scope support được cấp quyền.

~~~kotlin
import java.time.Instant

enum class FeedbackSource {
    PLAY_REVIEW, APP_STORE_REVIEW, PRIVATE_SUPPORT, PRIVATE_IN_APP
}

data class SourceIntake(
    val source: FeedbackSource,
    val raw: Int,
    val excluded: Int,
    val duplicates: Int
) {
    init {
        require(raw >= 0)
        require(excluded >= 0 && duplicates >= 0)
        require(excluded + duplicates <= raw)
    }
    val retained: Int get() = raw - excluded - duplicates
}

fun retainedTotal(sources: List<SourceIntake>): Int =
    sources.sumOf { it.retained }

data class DiagnosticCase(
    val source: FeedbackSource,
    val eventBuild: String,
    val consentGranted: Boolean,
    val opaqueSupportToken: String?,
    val consentExpiresAt: Instant?
)

data class DiagnosticTrace(
    val eventBuild: String,
    val opaqueSupportToken: String?,
    val traceVerified: Boolean,
    val issueFingerprint: String
)

enum class CorrelationResult {
    AGGREGATE_ONLY,
    NO_CONSENT,
    TOKEN_EXPIRED,
    NO_MATCH_FOUND,
    BUILD_MISMATCH,
    LINKED_TRACE
}

fun linkFeedbackToTrace(
    report: DiagnosticCase,
    trace: DiagnosticTrace?,
    now: Instant
): CorrelationResult {
    // Store reviews must not be individually joined to traces,
    // even if a nickname looks like a support account.
    if (report.source == FeedbackSource.PLAY_REVIEW ||
        report.source == FeedbackSource.APP_STORE_REVIEW
    ) {
        return CorrelationResult.AGGREGATE_ONLY
    }
    if (!report.consentGranted ||
        report.opaqueSupportToken.isNullOrBlank() ||
        report.consentExpiresAt == null
    ) {
        return CorrelationResult.NO_CONSENT
    }
    if (!now.isBefore(report.consentExpiresAt)) {
        return CorrelationResult.TOKEN_EXPIRED
    }
    if (trace == null ||
        !trace.traceVerified ||
        trace.opaqueSupportToken != report.opaqueSupportToken
    ) {
        return CorrelationResult.NO_MATCH_FOUND
    }
    if (report.eventBuild != trace.eventBuild) {
        return CorrelationResult.BUILD_MISMATCH
    }
    // E2: scoped case-to-trace link, NOT a proven root cause E3.
    return CorrelationResult.LINKED_TRACE
}
~~~

### Mã có chủ đích không làm gì

- Không đọc Store reviewer nickname, IP, IMEI, IDFA, Keychain hay raw account ID.
- Không gửi token vào Crashlytics custom keys **không có kiểm soát**, không lưu raw token trong logs; chỉ minh họa so khớp trong dịch vụ được phép.
- Không biến `LINKED_TRACE` thành `ROOT_CAUSE_VERIFIED`.
- Không tạo public response hay lấy quyền backend từ một feedback token.
- Không có `DataLoss = false` khi không match được một trace.
- Không tự close support case.
- Không chứng minh `SourceIntake` có đúng raw logs, chỉ kiểm bất biến cộng trừ.

Hệ thống thật cần xác minh quyền của người **gọi** hàm join, token TTL/revocation, rate limiting, audit, key rotation, retention/deletion và phép kiểm cross-account ở server.

## 47. JUnit: test số lượng triage và ranh giới privacy

~~~kotlin
import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Test

class FeedbackCorrelationTest {
    private val now = Instant.parse("2026-12-15T06:00:00Z")

    @Test fun rawFeedbackReconcilesTo144() {
        val sources = listOf(
            SourceIntake(FeedbackSource.PLAY_REVIEW, 48, 0, 0),
            SourceIntake(FeedbackSource.APP_STORE_REVIEW, 36, 0, 0),
            SourceIntake(FeedbackSource.PRIVATE_SUPPORT, 72, 12, 12),
            SourceIntake(FeedbackSource.PRIVATE_IN_APP, 24, 0, 12)
        )
        assertEquals(180, sources.sumOf { it.raw })
        assertEquals(12, sources.sumOf { it.excluded })
        assertEquals(24, sources.sumOf { it.duplicates })
        assertEquals(144, retainedTotal(sources))
    }

    @Test fun storeReviewCanNeverJoinPrivateTrace() {
        val publicReview = DiagnosticCase(
            FeedbackSource.PLAY_REVIEW,
            "72010", true, "not-real-token",
            Instant.parse("2026-12-16T06:00:00Z")
        )
        val trace = DiagnosticTrace(
            "72010", "not-real-token", true, "AN-314"
        )
        assertEquals(
            CorrelationResult.AGGREGATE_ONLY,
            linkFeedbackToTrace(publicReview, trace, now)
        )
    }

    @Test fun userCanDeclineDiagnostics() {
        val report = DiagnosticCase(
            FeedbackSource.PRIVATE_SUPPORT,
            "72010", false, null, null
        )
        assertEquals(
            CorrelationResult.NO_CONSENT,
            linkFeedbackToTrace(report, null, now)
        )
    }

    @Test fun expiredTokenCannotBeReused() {
        val report = DiagnosticCase(
            FeedbackSource.PRIVATE_SUPPORT,
            "72010", true, "scoped-token",
            Instant.parse("2026-12-14T06:00:00Z")
        )
        assertEquals(
            CorrelationResult.TOKEN_EXPIRED,
            linkFeedbackToTrace(report, null, now)
        )
    }

    @Test fun validPrivateTraceLinkIsOnlyEvidenceLevel2() {
        val report = DiagnosticCase(
            FeedbackSource.PRIVATE_IN_APP,
            "72011", true, "opaque-1",
            Instant.parse("2026-12-16T06:00:00Z")
        )
        val trace = DiagnosticTrace(
            "72011", "opaque-1", true, "IS-902"
        )
        assertEquals(
            CorrelationResult.LINKED_TRACE,
            linkFeedbackToTrace(report, trace, now)
        )
    }

    @Test fun mismatchedBuildIsNotALink() {
        val report = DiagnosticCase(
            FeedbackSource.PRIVATE_SUPPORT,
            "72010", true, "opaque-2",
            Instant.parse("2026-12-16T06:00:00Z")
        )
        val trace = DiagnosticTrace(
            "71990", "opaque-2", true, "AN-314"
        )
        assertEquals(
            CorrelationResult.BUILD_MISMATCH,
            linkFeedbackToTrace(report, trace, now)
        )
    }

    @Test fun missingTraceMustNotMeanFalseReport() {
        val report = DiagnosticCase(
            FeedbackSource.PRIVATE_SUPPORT,
            "72010", true, "opaque-3",
            Instant.parse("2026-12-16T06:00:00Z")
        )
        assertEquals(
            CorrelationResult.NO_MATCH_FOUND,
            linkFeedbackToTrace(report, null, now)
        )
    }

    @Test fun categoriesMustTotalRetainedRecords() {
        assertEquals(144, listOf(54, 36, 24, 18, 12).sum())
        assertEquals(36, 6 + 8 + 22)
        assertEquals(54, 34 + 12 + 4 + 4)
        assertEquals(144, 40 + 72 + 32)
    }
}
~~~

**Các đoạn Kotlin/JUnit chưa chạy trên Gradle hoặc device thật.** `PASS` nếu chạy unit test trong project chỉ có nghĩa là logic mô phỏng đúng fixture, **chưa** xác nhận SDK collection, Store review fetch, backend authz hoặc end-to-end privacy đã qua QA.

### Các test quan trọng chưa được code snippet tự bao phủ

- Token user **revoked** ngay sau gửi, server cần lệnh revoke/deny mới.
- Duplicates cùng token nhưng ở **hai accounts khác nhau** phải bị security review, không gộp.
- Một comment có 2 issue labels nhưng chỉ 1 primary category.
- Screenshot chứa dữ liệu công việc không vượt DLP.
- Same public review ID được user sửa không tạo unique user mới.
- Feedback offline retry với same submission ID không sinh case mới.
- Android vitals crash/ANR events gửi trễ, không double-count device-day.
- iOS sessions và crash events từ opt-in cohort, không trộn TestFlight.
- Nếu confirmed draft loss thì hard stop bất kể feedback volume.

## 48. Swift OSLog và SQL warehouse: tách raw input khỏi aggregates

### 48.1. Swift: ghi feature metadata mà không ghi PII

Apple có [OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy) và `Logger`. Tránh logging raw texts/tokens ngay cả khi OS hỗ trợ `.private`; ít dữ liệu nhạy cảm được tạo ra ngay từ đầu sẽ giảm risk:

~~~swift
import Foundation
import OSLog

struct SafeFeedbackContext {
    let build: String
    let feature: String
    let offline: Bool
}

func recordSafeFeedbackContext(
    _ context: SafeFeedbackContext,
    logger: Logger
) {
    // Whitelist trusted, non-user-provided values before calling.
    logger.info("Feedback context build=\(context.build, privacy: .public) feature=\(context.feature, privacy: .public) offline=\(context.offline)")
    // Never log the user's raw review, draft text,
    // attachment path, one-time token or Apple Account.
}
~~~

Để dùng trong sản phẩm, cần đảm bảo `build`/`feature` **đến từ allowlist nội bộ**, không phải text từ URL/user, vì gắn `.public` cho string nhạy cảm sẽ để lộ dữ liệu. Mã chỉ minh họa, không chạy Swift/Xcode.

### 48.2. SQL: tổng hợp feedback theo đúng grain

Pseudocode SQL cho **bảng đã được ETL làm sạch**, chỉ chứa nhãn và trường metadata không định danh:

~~~sql
-- PostgreSQL-like example; timestamps normalized to UTC.
-- Raw review text and PII live in a separate access-controlled store.
CREATE TABLE feedback_case_snapshot (
    case_key          VARCHAR(90) NOT NULL,
    as_of_utc         TIMESTAMP NOT NULL,
    source            VARCHAR(30) NOT NULL,
    primary_symptom   VARCHAR(40) NOT NULL,
    case_state        VARCHAR(30) NOT NULL,
    triage_status     VARCHAR(25) NOT NULL,
    reported_build    VARCHAR(20),
    PRIMARY KEY(case_key, as_of_utc)
);

-- Count ONE as-of snapshot, not every historical revision.
SELECT primary_symptom, COUNT(*) AS case_count
FROM feedback_case_snapshot
WHERE as_of_utc = TIMESTAMP '2026-12-15 06:00:00'
  AND triage_status = 'RETAINED'
GROUP BY primary_symptom
ORDER BY case_count DESC;
~~~

`2026-12-15 06:00:00Z` là **15/12/2026 13:00 UTC+7**. Nếu nhiều as-of snapshots được lưu, một `COUNT(*)` không có filter sẽ thổi phồng case totals. `case_key` là **opaque internal case ID** chứ không phải Store nickname hay advertising ID.

### 48.3. SQL: metric table riêng biệt thay vì join cá nhân

~~~sql
CREATE TABLE technical_metric_snapshot (
    metric_key        VARCHAR(80) NOT NULL,
    platform          VARCHAR(20) NOT NULL,
    app_build         VARCHAR(20) NOT NULL,
    event_window_end  TIMESTAMP NOT NULL,
    as_of_utc         TIMESTAMP NOT NULL,
    numerator         BIGINT NOT NULL,
    denominator       BIGINT NOT NULL,
    numerator_unit    VARCHAR(40) NOT NULL,
    denominator_unit  VARCHAR(40) NOT NULL,
    PRIMARY KEY(
        metric_key, platform, app_build,
        event_window_end, as_of_utc
    )
);

-- Keep metric units visible to avoid mixing events and devices.
SELECT metric_key, platform, app_build,
       numerator, numerator_unit,
       denominator, denominator_unit,
       CASE WHEN denominator > 0
            THEN 100.0 * numerator / denominator
            ELSE NULL
       END AS percentage
FROM technical_metric_snapshot
WHERE as_of_utc = TIMESTAMP '2026-12-15 06:00:00';
~~~

Các con số kỹ thuật **không được** nhân bản khi join vào nhiều feedback cases. Nếu cần so xu hướng, join **aggregate bucket** theo platform/build/window đã kiểm, không join arbitrary event times/nickname để tạo user tracking.

## 49. Dashboard PM-07: vấn đề người dùng, kỹ thuật và mức chắc chắn

| Bảng | Chỉ số/tập dữ liệu | Cảnh báo đi kèm |
|---|---|---|
| **Voice of customer** | 180 raw,12 excluded,24 duplicates,144 retained, primary categories, source breakdown | Submissions/cases ≠ unique people; review publication lag |
| **Android health** | G/B perceived crash/ANR, L1 model vs other, version/time | Device-day denominators; Play reference thresholds |
| **iOS health** | G/B opt-in sessions/crash events/custom active-device impact, issue groups | Apple opt-in/sampling/reporting lag; no forced user join |
| **Backend/outbox** | Retryable write attempts, pending, receipt status and account isolation | Attempts ≠ operations/effects; no confirmed-loss inference |
| **Evidence linkage** | 20 private scan cases with consent,16 matched,4 no-match,34 public-only | Do not call this crash detection recall |
| **Support progress** | 40 resolved,72 investigating,32 awaiting; first/meaningful update SLA | Closure evidence, support owner, release status unknown |
| **QA/privacy** | Reproducer IDs, test status, diagnostic consent/revocation, DLP | `NOT_RUN` ≠ PASS; hard stop for data/authz |

### Các số liệu có thể hiển thị tại `as_of=15/12/2026 13:00 UTC+7`

| Phạm vi | Metric | Value | Đơn vị/mẫu số |
|---|---|---:|---|
| Feedback, intake12→13/12 | Raw submissions | **180** | Kênh hỗn hợp |
| Feedback, post-triage | Retained cases | **144** | Records, không people |
| Feedback, post-triage | Scan complaints | **54 (37,5%)** | 54/144 retained |
| Feedback, post-triage | Draft pending questions | **36 (25%)** | 36/144 |
| Feedback scan private | Consented links with trace | **16/20 (80%)** | Linkable private case subset |
| Feedback draft | Receipt/PENDING/Unknown | **6/8/22** | Case classification |
| Android B, 24h | Perceived crash affected | **72/2.400 =3%** | Device-days |
| Android B, 24h | Perceived ANR affected | **24/2.400 =1%** | Device-days |
| Android B L1, 24h | Perceived crash affected | **36/300 =12%** | L1 device-days |
| iOS B, 24h | Crash events/session | **40/1.600 =2,5%** | Opt-in events/sessions |
| iOS B, 24h | Custom crashed devices/active | **24/600 =4%** | Opt-in unique devices |
| Backend B, 24h | Retryable write attempt rate | **600/10.000 =6%** | HTTP attempts |
| Case snapshot15/12 | Open | **104 (72,222%)** | 104/144 records |
| Case snapshot15/12 | Resolved | **40 (27,778%)** | 40/144 records |

### Bốn cảnh báo vận hành nên có

1. `FEEDBACK_SPIKE_WITH_TELEMETRY_MISSING`: review/ticket tăng nhưng crash reporters thiếu/sampling lag; mở investigation, **không** tự loại user complaint.
2. `CRITICAL_DATA_OR_PRIVACY_REPORT`: một case confirmed lost draft/access leak; Security/Data hard stop và evidence retention.
3. `MODEL_SPECIFIC_CRASH`: Android L1 >=8% user-perceived crash; xem scope version/app, on-call đúng owner.
4. `RECEIPT_VS_PENDING_DIVERGENCE`: nhiều user hỏi “phiếu mất” nhưng local pending/server receipts khác; điều tra read model và retry, không hướng dẫn wipe data.

**Không cộng 144 feedback cases +72 Android crashed devices +40 iOS crashes thành256 unique impacted users.** Đó là ba đơn vị và các nguồn khác nhau. Dashboard chỉ an toàn khi metric/unit/source/window/coverage và uncertainty được hiển thị cạnh số.

## 50. Checklist Support Lead — nhận phản hồi mà không làm người dùng mất dữ liệu

### Trước phát hành

- [ ] Có kênh phản hồi **trong app** và **ngoài app** (support contact trên Store/web) cho người crash trước màn hình chính.
- [ ] Có primary taxonomy `SCAN_CRASH/DRAFT_PENDING_QUESTION/AUTH_TIMEOUT/SYNC_DELAY/OTHER` và nhãn accessibility/data/security, versioned.
- [ ] Form mô tả expected/actual, bước tái hiện, build/OS/network, **không buộc nhập thông tin nhạy cảm**.
- [ ] Consent diagnostics là tùy chọn, tách khỏi nút gửi; có thông tin mục đích/retention và privacy policy.
- [ ] Screenshot cần preview và redaction; không auto đính kèm màn hình phiếu.
- [ ] Support IDs không tự động trùng app analytics IDs; có kênh token do user chủ động cho phép.
- [ ] Có playbook “phiếu PENDING” và “mất ACK” trước khi khuyên người dùng thử lại.
- [ ] Có câu trả lời public/private theo trạng thái `INVESTIGATING/MITIGATED/FIX_AVAILABLE`.
- [ ] Có quy trình escalate P0 data leak/lost drafts, không chờ review/rating.
- [ ] Support agents biết quyền Play/App Store Connect, ai được public reply và cách sửa reply.

### Khi phiên bản B nhận phàn nàn

- [ ] Ghi `source_event_id`, `received_at`, `reported_event_time`, language, version/build nếu **thực sự có**.
- [ ] Một review Store thiếu version phải giữ `UNKNOWN_BUILD`, không mặc định B.
- [ ] Dedupe private submissions bằng stable IDs; không gộp reviews tương tự nhau thành một người.
- [ ] Loại spam/out-of-scope phải có lý do/audit; không loại chỉ vì review tiêu cực.
- [ ] Không dùng phone/email/account names từ review công khai để tìm Crashlytics identity.
- [ ] Phân loại primary symptom khác root cause; cho phép `UNVERIFIED` và `UNKNOWN`.
- [ ] Khi người dùng đồng ý diagnostics, chỉ gửi metadata/trace tối thiểu với token TTL và ACL.
- [ ] Nếu không consent, vẫn tiếp nhận lời kể, không phạt hạ ưu tiên chỉ vì thiếu log.
- [ ] Public reply không yêu cầu OTP/passcode, ảnh phiếu nhạy cảm, token hay remote access không an toàn.
- [ ] Không khuyên gỡ app hoặc xóa storage khi có bản nháp ngoại tuyến chưa xác nhận sync.
- [ ] Với review “không thấy phiếu”, hỏi trạng thái local vs server **qua kênh private**, không nêu receipt public.
- [ ] Nếu lỗi đã tái hiện ở model/OS cụ thể, mô tả phạm vi thận trọng; không nói mọi users bị lỗi.
- [ ] Nếu có workaround QA xác nhận, nêu rõ giới hạn và các bước bảo toàn dữ liệu.
- [ ] Không hứa thời điểm App Store/Play approve bản mới chưa có provider evidence.
- [ ] Người dùng ngoài app/on-device inaccessible vẫn nhận meaningful updates qua contact channel chính thức.

### Khi gửi phản hồi và đóng case

- [ ] Phân biệt `ACKNOWLEDGED`, `MITIGATED`, `FIX_AVAILABLE`, `USER_CONFIRMED`, `RESOLVED`.
- [ ] Không tự đóng ticket khi bot gửi câu “Chúng tôi đã nhận”.
- [ ] Ghi `response_sent_at`, `case_owner`, `follow_up_due`, `release_build_if_fixed`, `user_confirmed_at`.
- [ ] Review public response có thể xuất hiện trễ (Apple tối đa24h theo doc), không báo là đã hiển thị tức thì.
- [ ] Khi user báo hotfix vẫn lỗi, mở lại case với **build tại lúc lỗi mới**.
- [ ] Những case chờ thông tin có owner, thời điểm nhắc hợp lý, privacy-aware contact.
- [ ] Case cũ có thể là đã giải quyết **theo người dùng** mà global technical issue vẫn còn; không suy global fix.
- [ ] Đóng incident/tuần phải có cả open backlog, chưa có consent, feedback themes chưa xác minh.
- [ ] Công bố status với uncertainty: đã tái hiện, đã xử lý server, đang chờ review, hoặc chưa có ETA.

## 51. Checklist Android/iOS/Backend — đối chiếu có thể tái hiện

### Android native và Play Console

- [ ] App versionCode, rollout track, Android API, model/RAM tier, foreground/background và network flags có source rõ.
- [ ] `user-perceived crash rate` dùng **unique crash-affected active device-days / active device-days**, không đếm events.
- [ ] `user-perceived ANR rate` có denominator tương ứng, không cộng ANR users với crash users nếu overlap chưa biết.
- [ ] Play overall crash threshold1,09% và ANR0,47%, per-phone-model8% được hiểu đúng là Play reference **không là SLA nội bộ**.
- [ ] Vitals device-model segmentation không lấy 36 affected L1 chia tổng2400 rồi gọi L1 rate.
- [ ] Crashlytics custom keys không chứa PII/token/ticket IDs; SDK opt-in/collection policy kiểm.
- [ ] Java/Kotlin/native crash stack được symbolicate/obfuscation mapping R8 đúng build.
- [ ] App báo lỗi từ `Activity`/Compose có user consent, background work retry idempotent và session/user isolation.
- [ ] Khi crash xảy ra trước SDK, không ghi “không có lỗi” dựa thiếu trace.
- [ ] Room local drafts, attachments/outbox giữ qua hotfix; không bật destructive migration để che vấn đề.
- [ ] TalkBack, offline/loading UI và quyền camera được test nếu users phàn nàn dù không có crash.

### iOS native và App Store Connect

- [ ] `CFBundleShortVersionString`, `CFBundleVersion`, iOS version, device class, TestFlight vs App Store phân biệt.
- [ ] Apple Analytics crashes/events, sessions, active devices và opt-in scope được khai báo riêng.
- [ ] Không gọi `40/1600` là unique users crash; `24/600` là một custom device ratio có source riêng.
- [ ] Giữ đúng `.xcarchive`/dSYM UUID cho crash group `IS-902` và các versions trước.
- [ ] Xcode Organizer không bao phủ mọi jetsam/watchdog/thermal/invalid-signature event; có device diagnostic plan.
- [ ] MetricKit daily payload/diagnostics lag được ghi, không lấy missing data làm zero.
- [ ] `Logger`/OSLog privacy modifiers giữ PII private; không đánh `.public` cho user-generated strings.
- [ ] TestFlight feedback screenshots/emails được cấp quyền, redaction, retention theo docs.
- [ ] StoreKit review prompt không được dùng thay `Report a Problem`; user có thể tắt request prompt.
- [ ] SwiftData/Core Data/local file protection/Keychain/extension data không bị xóa khi sửa crash.
- [ ] VoiceOver/Dynamic Type, permissions, background recovery, iPhone/iPad được kiểm ngoài crash telemetry.

### Backend và observability

- [ ] Định nghĩa retryable HTTP error/timeout theo **attempt** không theo users, tránh double-tag một attempt.
- [ ] Stable `(accountScope, opId, bodyHash)` và ledger đảm bảo replay một logical operation tạo đúng một effect.
- [ ] `PENDING/UNKNOWN_OUTCOME/ACKED/CONFLICT` có transitions rõ, không auto ACK khi timeout.
- [ ] Backend authorization chặn account B đọc/xóa dữ liệu A dù UI đã bị lỗi.
- [ ] Server request spans có `requestId`, `routeClass`, status, duration, retry attempt và safe trace context, **không** raw phiếu.
- [ ] Khi 6 case có receipt nhưng UI không hiển thị, kiểm read model/cache/account filters.
- [ ] Khi 8 cases còn PENDING, không tự đánh dấu lost, xây retry/repair UX.
- [ ] Với 22 cases thiếu chứng cứ, có support/privacy-aware follow-up, không tự kết luận zero loss.
- [ ] P95/P99 latency đo theo **cùng route/OS/build/region/time window**, không suy chỉ vì review “chậm”.
- [ ] Error budget/halt/kill flag cần owner và evidence; một account leak P0 chặn dù crash rate giảm.
- [ ] Sau fix, monitor đúng build/feature, test re-open/outbox and accessibility; đo meaningful user outcome.
- [ ] Không gửi raw analytics data chứa dữ liệu khách hàng vào issue tracker/chat ngoài ACL.

## 52. Checklist Analytics/QA/Incident Command — giữ báo cáo có thể giải thích

### Data contracts và data governance

- [ ] Một dashboard row có `metric`, `unit`, `source`, `platform`, `app_build`, `window`, `timezone`, `as_of`.
- [ ] Store review, rating, private ticket, in-app feedback, crashed device-day, crash event, HTTP attempt là **metric namespaces khác**.
- [ ] Ghi ngày user report vs ngày Store public vs thời điểm kỹ thuật xảy ra, không sửa event time theo ingest.
- [ ] Chỉ nối case→diagnostic nếu explicit consent/token, same scope, unexpired, caller ACL; giữ `MATCHED/NO_MATCH/NO_CONSENT`.
- [ ] Có retention/redaction policy cho raw review text, beta screenshots, support notes và crash custom keys.
- [ ] Có dữ kiện Store reviews không public ngay, analytics opt-in/lag, và feedback sent offline.
- [ ] Tránh inference identity từ aggregate nhỏ (device×region×hour) hoặc hashed email matching.
- [ ] AI/NLP chỉ tạo classification suggestions; human review trong các trường hợp nghi security/data và đa ngôn ngữ.
- [ ] Keep versioned taxonomy/attribution/rules, chỉ dùng reporting snapshots đúng `as_of`, không cộng lịch sử nhiều snapshots.
- [ ] Tỷ lệ `linked cases /consented cases` không gọi là telemetry completeness cho toàn bộ user population.
- [ ] KPI app usability còn phải gồm task completion, accessibility, support feedback và confidence, không chỉ crash rate.

### QA regression tối thiểu cho PM-07

- [ ] `180−12−24=144` với source-retained `48+36+48+12=144`.
- [ ] Category matrix hàng48/36/48/12, cột54/36/24/18/12 đúng tổng144.
- [ ] Android baseline G20/4.000=0,5% crash,8/4.000=0,2% ANR.
- [ ] Android B72/2.400=3% crash,24/2.400=1% ANR.
- [ ] L1 crash36/300=12%, other36/2.100≈1,714%, không gán ANR breakdown không có.
- [ ] iOS G24/8.000=0,3% crash events/session, custom12/2.400=0,5% affected devices.
- [ ] iOS B40/1.600=2,5% events/session, custom24/600=4% affected devices.
- [ ] Backend G100/10.000=1%, B600/10.000=6%, **không** suy 600 unique lost drafts.
- [ ] Scan cases54=34 public không join+20 private consent; 20=12 Android+4 iOS+4 no-match.
- [ ] `16/20=80% link rate among consentable`, `16/54≈29,630% matched among scan cases` nhưng không là detection sensitivity.
- [ ] Draft cases36=6 receipt+8 PENDING+22 unknown, trong đó unknown18 public+4 private.
- [ ] Case snapshot144=40 resolved+72 investigating+32 awaiting, open104.
- [ ] P0 privacy/data hard stop không bị bỏ qua dù rating cao/không có crash.
- [ ] Public reviews không thể truy private traces bằng nickname/đoán account.
- [ ] Token hết hạn/revoked và feedback submitted offline không tạo cross-account leak.
- [ ] Store review prompt không bị user satisfaction screening; direct error report luôn có thể truy cập.
- [ ] Test trên Android/iOS supported devices và OS models cần có `testRunId`; các test kế hoạch PM-xx **để `NOT_RUN`** khi chưa có execution.
- [ ] Incident owner duyệt trạng thái `MITIGATED/FIX_AVAILABLE/RESOLVED` với evidence, không chỉ PR merge.

### Sau khi xử lý incident

- [ ] Root cause notes tách được **verified evidence** và assumption.
- [ ] Postmortem tập trung học và cải tiến quy trình, không dùng review sentiment đổ lỗi người dùng.
- [ ] Release gates theo OS/device/source/time window và rollout blast radius có owner.
- [ ] Support backlog vẫn có owner ngay cả khi nhóm kỹ thuật đã thấy health metrics cải thiện.
- [ ] Các bài học được đưa thành automated regression, device matrix và privacy checks.
- [ ] Không đợi có đủ 80 test PM-xx trên mọi app mới được xử lý P0 khẩn cấp; thực hiện containment an toàn và thử đúng rủi ro.
- [ ] Có buổi xem lại feedback themes định kỳ, nhưng không thay đổi hàng loạt access rights để “điều tra nhanh”.

## 53. Những phản mẫu làm dữ liệu phản hồi trở nên nguy hiểm

| Phản mẫu | Vì sao sai | Cách làm đúng |
|---|---|---|
| “54 scan feedback =54 users crash” | Case ≠ device ≠ event | Ghi grain |
| “144 triaged =144 người bị ảnh hưởng” | Một user nhiều nguồn, không join | Report records |
| “Store review không có crash log tức user bịa” | SDK/consent/jetsam/lag | `NO_MATCH/UNKNOWN` |
| “Hai người cùng nickname chắc cùng device” | Identity inference, privacy | Không join |
| “Cứ match bằng IP/time” | Fingerprinting/false match | User-consented support token |
| “Review 1 sao là P0, 5 sao là P3” | Rating khác impact | Severity theo data/safety |
| “Play chưa public review tức không có report” | Play review-publication delay | Source state/as-of |
| “Apple reply sent là đã xuất hiện tức thì” | Reply có thể pending24h | Observed state |
| “TestFlight feedback = App Store production” | Beta sample khác | Phân biệt channel |
| “TestFlight screenshot luôn public-safe” | Có thể chứa ảnh nhạy cảm | Redact/ACL |
| “Nút rating API có thể đọc số sao user chọn” | Không phải bug-report/data pipe | Form support riêng |
| “Hỏi user thích app trước khi hiển thị Play review” | Review gating/manipulation | Không hỏi dự đoán sao |
| “Bắt gửi diagnostics mới cho báo lỗi” | Consent không tự nguyện | Optional opt-in |
| “`.take(500)` loại PII” | Chỉ cắt ký tự | Redaction/DLP |
| “Crashlytics hỗ trợ userID nên ghi raw email” | Thu quá mức/PII | Minimal scoped context |
| “Timestamp giống là đủ nối review/crash” | Nhiều user cùng giờ | Consent token |
| “Có token match là root cause verified” | E2 khác E3 | Reproducer + stack |
| “Tất cả review mô tả crash đều có stack” | Crash-before-init/jetsam | Device diagnostics |
| “72 crash devices +24 ANR =96 affected” | Overlap chưa biết | Two metrics |
| “Android Vitals crash rate = crash events/sessions” | Device-day metric | Daily active device denominator |
| “iOS40 crashes/1600 sessions=2,5% users” | Events/session ≠ users | Label đúng |
| “L1 model36/2400=1,5% model rate” | Mẫu số model sai | 36/300=12% |
| “600 retryable HTTP errors =600 lost drafts” | Attempt ≠ operation/effect | Ledger/receipt |
| “Không thấy phiếu => server đã xóa” | Local PENDING/read cache | Inspect layers |
| “6 receipts tức6 users đã hết lỗi UI” | Server commit ≠ screen refreshed | Verify outcome |
| “22 unknown =22 data loss” | Thiếu evidence | Safe follow-up |
| “22 unknown =0 data loss toàn app” | Cũng thiếu evidence | Do not claim zero |
| “Clear storage rồi cài lại để xem” | Có thể mất offline drafts | In-place/device-safe QA |
| “Gọi `ACKED` khi POST được gửi” | Mất HTTP response | Receipt-based transitions |
| “P95 2s nghĩa95% users chậm” | Percentile request không là user share | Proper interpretation |
| “Sent public reply = case resolved” | Không chứng minh fix/user outcome | Track case states |
| “40 resolved cases =40 users đã update H” | Case vs update status | Provider+device evidence |
| “Lỗi Android/iOS cùng nhãn phải chung root” | SDK/OS khác | Independent repro |
| “Không có metric thì khỏi hỏi user nữa” | Đánh mất user signal | Support path |
| “Phân loại tự động luôn đúng” | Language/sentiment bias | Human QA |
| “Dashboard không cần `as_of`” | Lag, reviews thay đổi | Snapshot & watermark |
| “Feedback tăng chắc bản B gây ra” | Exposure/campaign/bias | Causal caution |
| “Có one-to-one mapping review→account” | Không có key/permission | Aggregate only |
| “Không phân biệt app build lúc lỗi/lúc reply” | Hotfix state thay đổi | Separate version fields |
| “Mọi tickets sau release đều B” | User có thể dùng G/test | Source-specific tagging |
| “Một P0 leak chờ số review lớn mới mở incident” | Security hard stop | Immediate escalation |
| “Lưu screenshot/raw diagnostics vĩnh viễn” | Privacy/retention | TTL+ACL+deletion |
| “Đã có checklist nghĩa đã chạy QA” | Docs khác execution | Test evidence IDs |
| “Để số khớp, bịa absent app IDs” | Sai đạo đức đo lường | Report missingness |
| “Chỉ cần crash/ANR, không cần accessibility” | Nhiều lỗi UX không crash | Task feedback & a11y QA |

**Một hệ thống hỗ trợ có trách nhiệm phải coi người dùng là nguồn thông tin cần được lắng nghe, không phải một mã thiết bị để theo dõi.**

## 54. Nguồn chính thức và những giới hạn cần đối chiếu

Các đường dẫn được rà soát về các tuyên bố chính **ngày 15/12/2026**. Quyền/tính năng Console, telemetry scopes, tỷ lệ và thresholds có thể được cập nhật; khi điều hành incident thật, kiểm tài liệu mới nhất và account role thực. **Tất cả số liệu `PM-07` là synthetic**.

### Google Play reviews, Android vitals và hỗ trợ

- [Google Play Console Help — View and analyze ratings and reviews](https://support.google.com/googleplay/android-developer/answer/138230): review có thể bị giữ khoảng24h trước khi public, review updates, ratings, review clusters và Reply to Reviews.
- [Google Play Developer API — Reply to Reviews](https://developers.google.com/android-publisher/reply-to-reviews): API integration đọc/trả lời review với cấp quyền thích hợp.
- [Android Developers — Google Play In-App Review](https://developer.android.com/guide/playcore/in-app-review): dialog quota, không user opinion screening hay thay review card.
- [Android Developers — Crashes in Android vitals](https://developer.android.com/google/play/vitals/crash): user-perceived crash rate, denominator device-days, overall1,09% và per-phone-model8%.
- [Android Developers — ANRs in Android vitals](https://developer.android.com/google/play/vitals/anr): perceived ANR rate, overall0,47% và per-device-model8%.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): performance/stability dimensions; lưu ý source scope.
- [Firebase Crashlytics — Customize crash reports](https://firebase.google.com/docs/crashlytics/customize-crash-reports): custom logs/keys, nonfatal và collection options.
- [Firebase Crashlytics — Understand crash reports](https://firebase.google.com/docs/crashlytics/understand-crash-reports): issue grouping, versions và report evidence.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable background work khi feedback/operations offline.
- [Android Developers — Room database migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo vệ dữ liệu qua app updates.
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): non-crash UX/assistive technology concerns.

### Apple App Store, TestFlight, crash diagnostics và SDK

- [Apple — View ratings and reviews](https://developer.apple.com/help/app-store-connect/monitor-ratings-and-reviews/view-ratings-and-reviews): filters theo platform/version/vùng/rating.
- [Apple — Respond to reviews](https://developer.apple.com/help/app-store-connect/monitor-ratings-and-reviews/respond-to-reviews): roles, public replies/edit/delete, có thể mất đến24h xuất hiện.
- [Apple — App Store ratings and reviews best practices](https://developer.apple.com/app-store/ratings-and-reviews/): trả lời có trách nhiệm, không personal info/spam.
- [Apple — View tester feedback](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-tester-feedback/): TestFlight screenshots/comments/crashes, anonymity differences, privacy và download period.
- [Apple — View build status and metrics](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-build-status-and-metrics): TestFlight installs/sessions/crashes/feedback.
- [Apple — Requesting App Store reviews](https://developer.apple.com/documentation/storekit/requesting-app-store-reviews): StoreKit prompt giới hạn và không bảo đảm hiện.
- [Apple — RequestReviewAction](https://developer.apple.com/documentation/storekit/requestreviewaction): SwiftUI review request semantics.
- [Apple — App Analytics metric definitions](https://developer.apple.com/help/app-store-connect-analytics/reference/metrics-definitions): crashes/sessions/active devices, opt-in and privacy thresholds.
- [Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): Organizer/dSYM, jetsam, watchdog và device reports.
- [Apple — MetricKit](https://developer.apple.com/documentation/metrickit): performance/diagnostics theo OS/SDK availability.
- [Apple — OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy): privacy modifiers để redaction thông tin dynamic.
- [Apple — Core Data](https://developer.apple.com/documentation/coredata): persistent data và migrations khi sửa app.
- [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): privacy/consent theo nền tảng.

### Security, reliability và support quality

- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile data privacy/storage/authentication/network controls.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): thực hành kiểm dữ liệu nhạy cảm trong app/logs.
- [Google SRE Workbook — Incident response](https://sre.google/workbook/incident-response/): incident roles, impact, communication, mitigation.
- [Google SRE Workbook — Postmortem culture](https://sre.google/workbook/postmortem-culture/): root cause, prevention and follow-up.
- [Google SRE Workbook — Monitoring distributed systems](https://sre.google/workbook/monitoring/): alert quality, data latency và metrics context.

**Cảnh báo học thuật:** QA matrix, Kotlin/JUnit, Swift, SQL, timeline PM-07 chưa được chạy với Store Connect, Play Console, thiết bị hoặc backend thật. Nội dung này thuộc bước **STEP 4 viết tài liệu**, không phải STEP 6 đánh giá nội dung chuyên môn hoặc giấy chứng nhận vận hành production.

## 55. Kết luận

**Thu phản hồi sau phát hành không chỉ là đếm review 1 sao, và đối chiếu kỹ thuật không phải tra ngược danh tính người viết review.** Cần nghe đúng triệu chứng, dùng evidence theo mức quyền cho phép, phân tích đúng mẫu số rồi trả lời người dùng dựa trên trạng thái thực.

Mười nguyên tắc thiết yếu:

1. **Rating, review, ticket, feedback case, crash event, affected device, session và HTTP attempt khác đơn vị**; không cộng/chia tùy tiện.
2. **Store feedback có độ trễ và mẫu người tự chọn**; public review không thay private support diagnostics.
3. **Tách Store rating prompt khỏi kênh báo lỗi**, không hỏi câu sàng lọc sao hoặc ép user bật tracking để phản hồi.
4. **Consent-based token chỉ cho phép liên kết case-to-trace trong phạm vi có quyền**, không tự khẳng định root cause hoặc theo dõi account.
5. **Dùng version tại event, event time, ingestion/publication time và `as_of`**, hiểu telemetry opt-in/lag.
6. **Android vitals là device-day perceived crash/ANR**, iOS app analytics có events/sessions/opt-in device scope; không tráo mẫu số.
7. **Phân biệt local PENDING, server receipt và UI state**, không gọi phiếu mất hoặc đã đồng bộ khi thiếu chứng cứ.
8. **P0 data/privacy không chờ crash spike hoặc review count cao**; review một sao không quyết định severity một mình.
9. **Kết luận root cause cần stack/reproducer và kiểm phản ví dụ**, còn kết luận user resolved cần outcome/follow-up.
10. **Giữ backlog, owner, uncertainty và regression actions sau hotfix**, không đóng incident vì đã gửi public reply.

Trong fixture PM-07, đội nhận **180 raw submissions**, loại12 out-of-scope và24 private duplicates để còn **144 triaged records**. Trong đó có54 phản ánh scan, nhưng chỉ **20 private cases có consent token** và **16 được link với một technical cluster**, không suy 16 users hoặc toàn bộ54 cùng root cause. Android B có perceived crash **72/2.400=3%** và ANR **24/2.400=1%**; L1 model **36/300=12%** crash. iOS B có **40/1.600=2,5% crash events/session**, khác custom **24/600=4% unique affected devices**. Backend B có **600/10.000=6% retryable write attempts**, không phải600 lost drafts. Trong36 câu hỏi về bản nháp, **6 có receipt,8 PENDING,22 chưa đủ evidence**; tình trạng cuối **40 resolved,104 open cases**. Tất cả là dữ liệu **mô phỏng**, không phải tài khoản hoặc app thật.

**Giám sát sau phát hành chỉ đáng tin khi mỗi phản ánh được tôn trọng, mỗi phép đo có mẫu số đúng, mỗi phép nối có quyền hợp lệ và mỗi lời hứa hỗ trợ đều có bằng chứng.**








