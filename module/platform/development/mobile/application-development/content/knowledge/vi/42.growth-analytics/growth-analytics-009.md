# Thử nghiệm onboarding hoặc paywall với phân nhóm ổn định, cấu hình theo phiên bản và guardrail về crash, hoàn tiền

> **Chương:** Đo tăng trưởng di động  
> **Phạm vi học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK native, vòng đời ứng dụng, quyền truy cập, lưu trữ offline, tác vụ nền và đánh giá giải pháp đa nền tảng.  
> **Mục tiêu:** Thiết kế A/B test onboarding hoặc paywall trên app di động sao cho assignment ổn định, cấu hình tương thích với nhiều phiên bản client, sự kiện đo lường có thể kiểm chứng và guardrail bảo vệ chất lượng sản phẩm, đặc biệt crash và hoàn tiền.  
> **Giới hạn:** Các ví dụ, mã cấu hình, số liệu và ca kiểm thử trong bài là minh họa. Chúng không phải kết quả thực nghiệm trên ứng dụng thật, không phải cam kết về conversion và chưa được chạy trên thiết bị/SDK cụ thể.

Một nhóm sản phẩm muốn thử onboarding ngắn hơn để tăng tỷ lệ người dùng hoàn tất thiết lập, hoặc thử một bố cục paywall mới để cải thiện tỷ lệ mua gói. Nếu chỉ chia traffic 50/50 ở server rồi gửi một cờ boolean cho app, kết quả có thể sai: người dùng đổi thiết bị bị đổi nhóm, app cũ không hiểu config mới, exposure được ghi dù màn hình chưa xuất hiện, giao dịch được tính hai lần sau retry, hoặc variant tăng mua nhưng cũng tăng crash và refund.

Một thử nghiệm mobile đáng tin phải nối được năm việc: **xác định ai đủ điều kiện, gán nhóm ổn định, phục vụ đúng cấu hình cho đúng build, ghi nhận exposure và business outcome chính xác, rồi quyết định dựa trên metric cùng guardrail**. Android và iOS có thể phát hành lệch ngày, chạy nhiều phiên bản song song, bị OS dừng giữa flow và gửi event muộn khi có mạng. Vì vậy experiment design cần hiểu cả analytics lẫn lifecycle, store billing, offline persistence và release operations.

## 1. Mục đích và cấu trúc của một mobile experiment

### 1.1. A/B test là một quyết định có kiểm soát

Một experiment so sánh các trải nghiệm được xác định trước trên những nhóm người dùng được phân bổ theo quy tắc. Thử nghiệm cần trả lời:

- **Hypothesis:** thay đổi nào được kỳ vọng cải thiện hành vi nào và vì sao?
- **Population:** ai đủ điều kiện tham gia?
- **Randomization unit:** phân nhóm theo account, installation hay một đơn vị khác?
- **Variants:** mỗi nhóm nhìn thấy chính xác trải nghiệm nào?
- **Exposure:** thời điểm nào được xem là người dùng đã thực sự tiếp xúc?
- **Primary metric:** kết quả chính để ra quyết định là gì?
- **Guardrails:** điều gì phải không xấu đi vượt ngưỡng cho phép?
- **Duration/stopping rule:** chạy bao lâu, đạt cỡ mẫu nào và khi nào dừng?

Nếu không định nghĩa trước, nhóm có thể thay metric sau khi nhìn dữ liệu hoặc loại bỏ cohort bất lợi, làm kết luận mất tính kiểm chứng.

### 1.2. Feature flag, rollout và experiment khác nhau

| Cơ chế | Mục đích | Câu hỏi chính |
| --- | --- | --- |
| Feature flag | Bật/tắt capability theo điều kiện | Có thể bật an toàn cho cohort này không? |
| Progressive rollout | Tăng dần tỷ lệ người nhận release/feature | Bản mới có ổn định khi mở rộng không? |
| A/B experiment | So sánh các trải nghiệm theo randomization | Variant nào cải thiện outcome mà không phá guardrail? |
| Holdout | Giữ một nhóm không nhận can thiệp | Incremental impact so với baseline là bao nhiêu? |

Một flag có thể làm cơ chế phân phối variant, nhưng tự nó chưa tạo thành experiment. Nếu không có randomization, exposure, metric contract và phân tích phù hợp, việc bật flag 50% chỉ là rollout có phân nhóm.

### 1.3. Onboarding experiment

Onboarding có thể thử thứ tự màn hình, số bước, cách giải thích lợi ích, progress indicator, thời điểm hỏi quyền hoặc cách cho phép bỏ qua. Cần giữ nguyên những yêu cầu thiết yếu như consent, quyền riêng tư, điều khoản và khả năng tiếp cận. Không được làm variant cố ý che thông tin quan trọng hoặc ép user cấp quyền không cần thiết.

Ví dụ hypothesis: “Hiển thị hướng dẫn cốt lõi trước khi xin notification permission sẽ tăng tỷ lệ hoàn tất onboarding mà không làm giảm tỷ lệ bật thông báo ở nhóm user thực sự cần thông báo.” Primary metric có thể là onboarding completion trong một cửa sổ định trước; guardrail gồm crash-free sessions, permission denial, thời gian hoàn tất và support complaints.

### 1.4. Paywall experiment

Paywall có thể thử cách trình bày lợi ích, thứ tự gói, độ rõ ràng của trial, CTA hoặc vị trí xuất hiện. Giá, thời hạn, tự động gia hạn, điều kiện hủy và nội dung quan trọng phải hiển thị chính xác, nhất quán với store product metadata và chính sách áp dụng. Không thử nghiệm bằng cách giấu phí, tạo khan hiếm giả hoặc làm nút hủy khó tìm.

Ví dụ hypothesis: “Hiển thị rõ lợi ích của gói năm và chu kỳ thanh toán ngay trên lựa chọn mặc định sẽ cải thiện tỷ lệ mua đủ điều kiện mà không làm tăng refund, cancellation sớm hoặc billing errors.”

### 1.5. Experiment brief

Trước khi tạo config, viết brief ngắn:

~~~text
Experiment ID:
Owner / reviewer:
Product question:
Hypothesis and rationale:
Population / eligibility:
Randomization unit:
Variants and immutable definitions:
Primary metric / denominator / window:
Guardrails / thresholds:
Assignment and exposure rules:
Supported app versions / platforms:
Start, end and stopping rule:
Rollback / kill switch:
Analysis owner and decision date:
~~~

Brief là hợp đồng giữa Product, Mobile, Data, QA, Backend, Billing và Support. Mọi thay đổi về population, allocation, variant hoặc metric sau khi bắt đầu phải được version hóa và ghi lại.

### 1.6. Một experiment, một câu hỏi chính

Không thay đồng thời onboarding copy, permission timing, paywall price, billing flow và notification strategy rồi gọi kết quả là “onboarding test”. Khi nhiều yếu tố thay đổi, không thể biết yếu tố nào tạo effect. Nếu cần factorial design, phải định nghĩa interaction effects, sample size và analysis trước.

### 1.7. Phân biệt conversion và value

Conversion rate đo hành vi chuyển đổi trong một population/window cụ thể. Revenue, net revenue, retention, refund và lifetime value là outcomes khác nhau. Một variant có thể tăng purchase starts nhưng không tăng completed purchases; tăng gross revenue nhưng cũng tăng refunds; hoặc tăng trial starts nhưng giảm paid conversion sau trial. Không dùng một metric thay cho toàn bộ business value.

### 1.8. Mobile-specific constraints

Mobile clients không đồng thời cập nhật. App Store review, Play staged rollout, user auto-update settings, network availability và OS lifecycle tạo ra version skew. Một experiment có thể cùng lúc có Android build mới, iOS build cũ và người dùng offline nhiều ngày. Config và analysis phải ghi chính xác version nào có khả năng render variant nào.

## 2. Hypothesis, population và metric contract

### 2.1. Viết hypothesis có thể bác bỏ

Một hypothesis tốt nêu đối tượng, thay đổi, outcome và guardrail. Ví dụ:

> Với người dùng mới đủ điều kiện trên các app version hỗ trợ, onboarding 3 bước có progress indicator sẽ tăng tỷ lệ hoàn tất onboarding trong 24 giờ so với flow 5 bước, trong khi crash-free sessions và permission-denial rate không xấu đi quá ngưỡng đã đăng ký.

Hypothesis có thể sai. Nếu chỉ viết “variant B tốt hơn”, nhóm không biết metric, population hay điều kiện nào sẽ bác bỏ giả định.

### 2.2. Định nghĩa population trước randomization

Eligibility có thể dựa vào:

- User mới hay user quay lại theo định nghĩa server-side.
- Platform, app version và capability support.
- Quốc gia/market và store availability.
- Account type, subscription state hoặc quyền nghiệp vụ.
- Consent/analytics eligibility theo privacy policy.
- Không thuộc internal/test/fraud accounts.
- Không đang tham gia experiment xung đột.

Eligibility phải được tính nhất quán. Không dùng variant outcome để quyết định hồi tố ai được vào population.

### 2.3. Randomization unit

Chọn đơn vị phân nhóm theo cách người dùng trải nghiệm và dữ liệu outcome được ghi:

| Unit | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Account/user ID | Ổn định qua reinstall/thiết bị nếu identity hợp nhất đúng | Anonymous users chưa có account; cần xử lý identity merge |
| Installation ID | Có sẵn trước login, ổn định trong vòng đời installation | Reinstall/restore có thể tạo ID khác; một người có nhiều nhóm |
| Device ID | Có thể tồn tại qua nhiều session | Privacy restrictions, reset, shared device và không phù hợp làm định danh quảng cáo |
| Session ID | Phù hợp thử nghiệm trải nghiệm ngắn trong một session | User có thể thấy nhiều variants giữa sessions, contamination |
| Household/team/workspace | Hữu ích khi users ảnh hưởng nhau qua nhóm | Cần cluster randomization và phân tích theo cluster |

Không mặc định một unit phù hợp cho mọi experiment. Paywall/subscription thường cần account hoặc customer identity ổn định nếu business model có account; onboarding trước login có thể cần installation assignment rồi merge theo policy khi user đăng nhập.

### 2.4. Không dùng PII làm randomization key

Không hash email/phone rồi coi đó là anonymous ID. Hash vẫn có thể được đối chiếu và không giải quyết consent/privacy. Dùng opaque pseudonymous ID do hệ thống quản lý, có rotation/retention/access policy; không gửi raw identifier vào analytics event.

### 2.5. Stable deterministic assignment

Có thể gán variant bằng stable hash của experiment namespace và randomization key:

\[
b = H(\text{experimentId} \Vert \text{salt} \Vert \text{unitId}) \bmod 10{,}000
\]

Sau đó map bucket vào allocation ranges đã version hóa. Ví dụ 0–4,999 là A và 5,000–9,999 là B khi allocation 50/50. Hàm hash, encoding, salt, normalization và range mapping phải giống nhau giữa client/server nếu cả hai cùng có thể tính assignment. Trong thực tế nên có một assignment authority duy nhất hoặc contract được test chéo.

### 2.6. Persist assignment

Lưu experiment ID, unit type, opaque unit ID/reference, variant, allocation version, assignment timestamp và assignment source. Persist ở nơi phù hợp với identity lifecycle; không chỉ giữ trong memory hoặc React/Compose/SwiftUI view state. Nếu server là assignment authority, client cache response có expiry và signature/validation phù hợp.

### 2.7. Assignment không đổi theo mỗi app launch

Không random lại mỗi lần mở app. Một user nhìn A hôm nay và B ngày mai làm exposure bị contamination và outcome không còn gắn với một treatment. Assignment chỉ thay khi có quy tắc rõ: experiment mới, re-enrollment policy, identity merge được định nghĩa hoặc assignment version mới được phép áp dụng.

### 2.8. Identity merge và login

Nếu anonymous installation được gán A rồi đăng nhập account đã gán B trên thiết bị khác, không tự chọn ngẫu nhiên một nhóm. Xác định policy trước: account assignment có ưu tiên, giữ installation assignment cho tới hết experiment, hoặc loại user khỏi analysis khi collision. Ghi merge event và giữ audit trail; không sửa lịch sử exposure.

### 2.9. Reinstall, backup/restore và device change

Installation ID có thể thay khi reinstall hoặc thay thiết bị. Nếu experiment cần ổn định qua các trường hợp này, dùng account-level assignment hoặc server mapping sau authentication. Nếu chưa có identity, ghi rõ giới hạn và phân tích sensitivity. Không dùng fingerprinting trái privacy policy để cố nhận diện user.

### 2.10. Allocation và sample ratio

Allocation 50/50 chỉ là tỷ lệ dự kiến trong population đủ điều kiện. Sau khi thu thập, kiểm tra Sample Ratio Mismatch (SRM) giữa expected và observed assignments. SRM có thể do eligibility drift, assignment bug, event loss, app version support hoặc bucketing sai. Không đọc uplift trước khi giải thích SRM.

### 2.11. Assignment log độc lập outcome

Ghi assignment event ở thời điểm hệ thống gán nhóm, kể cả user chưa thấy variant. Không ghi assignment như exposure. Điều này cho phép phân biệt lỗi enrollment, lỗi render và user chưa quay lại app. Assignment logs giúp tính population denominator và kiểm SRM.

### 2.12. Experiment exclusion và mutual exclusion

Hai experiment có thể tác động cùng một screen/metric. Dùng exclusion group hoặc layer/namespace để tránh một user nhận các treatment xung đột. Nếu chạy đồng thời, ghi exposure và assignment từng experiment; phân tích interaction hoặc thiết kế orthogonal allocation. Không loại user sau khi thấy outcome bất lợi.

## 3. Event taxonomy: assignment, exposure và outcome

### 3.1. Ba sự kiện phải tách biệt

- **Assignment:** hệ thống gán unit vào experiment/variant.
- **Exposure:** user thực sự được hiển thị hoặc tương tác với treatment theo exposure rule.
- **Outcome:** hành vi hoặc kết quả business sau exposure, ví dụ hoàn tất onboarding, purchase confirmed hoặc refund.

Không dùng assignment thay exposure. Một user được gán variant B nhưng app chưa mở màn paywall thì chưa được coi là exposed paywall B.

### 3.2. Định nghĩa exposure theo màn hình thật

Với onboarding, exposure có thể là thời điểm màn đầu tiên của variant render thành công và visible theo rule đã định. Với paywall, exposure có thể là paywall đã xuất hiện đủ điều kiện nhìn thấy, có product data hợp lệ và variant UI được áp dụng. Không ghi exposure khi chỉ tải remote config, tạo view off-screen hoặc prefetch paywall.

### 3.3. Exposure event schema

~~~json
{
  "event_name": "experiment_exposure",
  "event_id": "evt-82f1",
  "occurred_at": "2026-12-15T08:30:00Z",
  "experiment_id": "paywall_layout_v2",
  "variant_id": "B",
  "assignment_version": 3,
  "config_version": 12,
  "app_version": "5.4.1",
  "build_number": 54102,
  "platform": "ios",
  "randomization_unit": "account",
  "exposure_surface": "annual_paywall",
  "session_id": "sess-opaque"
}
~~~

Schema minh họa. ID đều synthetic; production event cần opaque/pseudonymous keys theo privacy policy. Không đưa email, phone, advertising ID hoặc nội dung giao dịch nhạy cảm vào event.

### 3.4. Event naming và schema registry

Dùng tên event ổn định, snake_case hoặc convention đã chọn; tên biểu diễn hành động cụ thể. Mỗi event có schema version, required fields, optional fields, units, allowed enums và owner. Không đổi meaning của field mà giữ nguyên tên; nếu semantics đổi, tăng schema version hoặc tạo event mới.

### 3.5. Event time và ingestion time

Mobile event có thể được gửi muộn khi offline. Giữ occurred_at (event time), received_at (ingestion time) và timezone/clock quality nếu cần. Dùng server time cho giao dịch/receipt có thẩm quyền. Không dùng ingestion time để suy thứ tự hành vi nếu event queue upload lại sau vài giờ.

### 3.6. Deduplication và event ID

Mỗi event instance có stable event ID để deduplicate khi SDK retry. Một event được gửi hai lần không được tính hai lần. Event ID không thay operation ID: nhiều events (assignment, exposure, purchase confirmation, refund) có thể thuộc một logical transaction/experiment journey.

### 3.7. Offline event queue

Nếu user offline khi exposure hoặc onboarding completion xảy ra, lưu event vào durable queue có size/TTL limits và upload khi mạng trở lại. Giữ event time và event ID gốc; không tạo exposure mới chỉ vì retry upload. Khi queue đầy, ưu tiên events theo policy và ghi data-loss telemetry; không để analytics chiếm hết storage dành cho draft/outbox nghiệp vụ.

### 3.8. Exposure không đồng nghĩa view event chung

Một màn hình có thể render nhiều lần do recomposition, navigation restore hoặc lifecycle. Exposure phải deduplicate theo experiment/unit/variant/surface/window policy. Ghi một exposure cho mỗi lần screen render sẽ làm denominator sai. Nếu experiment đo repeated impressions, định nghĩa riêng impression count và exposure unit.

### 3.9. Outcome events cần source of truth

Onboarding completion có thể là domain state được lưu server hoặc client theo contract. Purchase phải dựa trên transaction/entitlement được xác minh theo store/backend flow, không dựa vào CTA tap hoặc sheet đóng. Refund/revocation cần đến từ store/server transaction lifecycle hoặc nguồn được xác thực.

### 3.10. Funnel events

Ví dụ paywall funnel:

1. Eligible user.
2. Assigned variant.
3. Paywall exposure.
4. Product details loaded.
5. Purchase initiated.
6. Store transaction pending/approved/failed/cancelled.
7. Entitlement verified.
8. Refund/revocation nếu có.

Mỗi bước có denominator rõ. Không lấy số purchase initiated chia cho toàn bộ assignments rồi gọi là paid conversion nếu user chưa hề thấy paywall.

### 3.11. Exposure và analysis population

Intention-to-treat (ITT) thường phân tích theo assignment trong eligible population, giữ cả user chưa expose theo định nghĩa protocol; điều này đo hiệu quả chính sách phân phối. Exposure-based analysis trả lời câu hỏi khác và có nguy cơ selection bias nếu user tự quyết định có mở screen. Báo cáo cần ghi estimand và population, không đổi qua lại để chọn kết quả đẹp.

### 3.12. Consent và analytics eligibility

Chỉ thu thập events theo consent/legal basis và policy sản phẩm. Nếu user không cho phép analytics, experiment có thể vẫn cần assignment để phục vụ feature nhưng không được tự động gửi analytics cá nhân. Cần phân biệt product operation telemetry tối thiểu với analytics event theo consent; review privacy trước launch.

## 4. Remote configuration và version compatibility

### 4.1. Config là hợp đồng có version

Remote config cần chứa experiment ID, variant, allocation/config version, eligibility, payload schema, supported app version range, platform constraints, start/end time, expiry/TTL và kill-switch state. Không chỉ gửi một boolean như `newPaywall=true` mà thiếu định nghĩa variant và compatibility.

### 4.2. Ví dụ config có schema

~~~json
{
  "schema_version": 2,
  "experiment_id": "onboarding_flow_v3",
  "allocation_version": 4,
  "config_version": 17,
  "status": "running",
  "start_at": "2026-12-15T00:00:00Z",
  "end_at": "2027-01-15T00:00:00Z",
  "platforms": ["android", "ios"],
  "min_app_version": "5.2.0",
  "variants": {
    "A": {"flow": "onboarding_legacy"},
    "B": {"flow": "onboarding_compact"}
  },
  "allocation": {"A": 5000, "B": 5000},
  "fallback_variant": "A",
  "kill_switch": false
}
~~~

Config minh họa. Production schema cần validate types, ranges, signature/authenticity nếu phù hợp, version compatibility và default-safe behavior. Không tin config chưa validate hoặc lấy từ nguồn không xác thực.

### 4.3. Atomic config snapshot

Tải config, validate toàn bộ payload và commit snapshot nguyên tử. Không cập nhật từng field riêng khiến app đọc trạng thái nửa cũ nửa mới. Ghi config version/hash đã dùng cho session/exposure để analytics có thể tái dựng treatment thật.

### 4.4. Config version khác app version

App version/build mô tả binary đang chạy; config version mô tả remote behavior; experiment allocation version mô tả cách phân bổ. Chúng độc lập và phải ghi riêng. Cùng một app build có thể chạy config khác nhau theo thời gian; cùng config có thể được hỗ trợ bởi nhiều app builds.

### 4.5. Schema compatibility

Client phải kiểm schema version và capability. Nếu gặp field mới không biết, bỏ qua field optional an toàn; nếu field required hoặc behavior không hỗ trợ, dùng fallback. Không mặc định unknown variant thành B hoặc bật feature. Backend không nên gửi config đòi app cũ gọi API chưa tồn tại.

### 4.6. Minimum/maximum app version

Định nghĩa version range hoặc capability requirements theo platform. App cũ có thể không có screen mới, billing API mới hoặc event schema. Nếu không hỗ trợ, loại khỏi eligibility hoặc phục vụ baseline. Không chỉ so version string lexicographically; dùng semantic version/build rules có test.

### 4.7. Config cache và TTL

Cache config để hỗ trợ startup/offline, nhưng có TTL và stale policy. Ghi fetched_at, expires_at, config version và last validation result. Nếu config stale, không tự thay treatment giữa session; dùng snapshot an toàn hoặc baseline theo policy. Với paywall, không hiển thị giá/terms cũ nếu product metadata không được xác minh.

### 4.8. Offline behavior

Khi offline, app có thể dùng cached assignment/config còn hợp lệ để giữ experience nhất quán. Nếu chưa có assignment/config hợp lệ, chọn baseline safe hoặc không tham gia experiment. Không random local mỗi lần offline rồi đổi nhóm khi reconnect. Ghi event upload sau với occurred_at và config snapshot.

### 4.9. Snapshot theo session hoặc flow

Khi onboarding/paywall flow bắt đầu, capture immutable treatment snapshot cho flow đó. Nếu remote config đổi trong lúc user đang đi qua 3 màn onboarding, không trộn step 1 của A và step 2 của B. Áp config mới ở flow/session kế tiếp theo policy; ghi snapshot ID.

### 4.10. Kill switch và rollback

Kill switch phải tắt treatment an toàn mà không làm mất draft, entitlement hoặc state đã commit. Với onboarding, có thể fallback về flow baseline ở lần entry tiếp theo. Với paywall, dừng exposure mới nhưng vẫn phải cho user quản lý subscription/restore purchases và xử lý giao dịch đang pending. Không hủy/ghi đè purchase transaction vì experiment bị dừng.

### 4.11. Config rollout không phải experiment allocation

Có thể rollout config tới 5% app installs trước khi phân nhóm 50/50 trong cohort eligible. Hai tỷ lệ này khác nhau. Ghi rollout cohort và experiment allocation riêng; nếu config chỉ đến được một platform/build, population phân tích phải phản ánh thực tế.

### 4.12. Version pinning và audit

Lưu config snapshot, allocation version, schema version và change log cho mỗi experiment. Mọi thay đổi allocation/payload khi đang chạy phải tạo version mới, có reviewer và thời điểm hiệu lực. Không sửa trực tiếp config cũ mà không audit; nếu variant definition đổi, cân nhắc dừng và tạo experiment mới.

### 4.13. Feature capability negotiation

App có thể gửi platform, app version/build và capability set (ví dụ paywall layout v2, StoreKit API level, billing library capability). Server chỉ cấp config tương thích. Capability không chứa device fingerprint/PII; giữ set nhỏ và có version.

### 4.14. Remote config failure

Nếu fetch fail, parse fail, signature invalid hoặc schema không hỗ trợ, ghi error category và fallback. Không để remote config outage làm app không mở được hoặc chặn người dùng quản lý subscription. Tách lỗi config service khỏi lỗi business API.

## 5. Lifecycle mobile và tính ổn định của treatment

### 5.1. Activity/scene lifecycle có thể ngắt experiment flow

Android Activity có thể recreate; process có thể bị kill. iOS app/scene có thể background, suspend hoặc terminate. Onboarding/paywall state không được chỉ nằm trong view memory. Persist flow state/snapshot đủ để khi quay lại, user tiếp tục đúng variant và không ghi exposure/purchase duplicate.

### 5.2. Configuration không được đổi giữa một flow

Khi flow bắt đầu, capture assignment + config snapshot. Nếu app foreground trở lại và nhận config version mới, chỉ áp dụng cho flow tiếp theo trừ khi thay đổi là safety kill switch. Nếu kill switch bắt buộc áp ngay, chuyển về fallback ở một boundary an toàn và log reason.

### 5.3. Android process death và saved state

Compose/Activity/ViewModel state có lifecycle riêng; SavedStateHandle chỉ giữ state phù hợp, không thay durable storage cho business operations. Lưu experiment assignment và onboarding progress theo account/install policy. Không ghi purchase success vào SavedState trước khi transaction/entitlement được xác minh.

### 5.4. iOS scene restoration

SwiftUI/UIKit scene state có thể restore khi scene được tạo lại. Lưu navigation/flow snapshot đúng scope; không dùng singleton global để chia assignment giữa account hoặc nhiều windows. Với iPad nhiều scenes, mỗi scene có thể mở một journey; assignment của account vẫn ổn định, exposure phải ghi theo policy.

### 5.5. App background giữa paywall và store sheet

Store purchase UI có thể làm app inactive/background hoặc hệ thống hiển thị sheet. Khi callback quay lại, reconcile transaction state từ StoreKit/Google Play Billing/backend; không kết luận purchase fail chỉ vì view biến mất hoặc app lifecycle đổi. Persist pending operation ID.

### 5.6. Double tap và repeated navigation

Disable CTA trong thời gian action pending có thể giảm double tap, nhưng không đủ bảo vệ. Dùng transaction/request idempotency, purchase state machine và guard ở domain/backend. Repeated screen mount hoặc recomposition không được tạo purchase attempt mới.

### 5.7. Background event upload

Exposure/outcome events có thể upload sau khi app resume. Ghi occurred_at, event ID, config snapshot và app/build metadata tại thời điểm event xảy ra. Không đổi variant hoặc timestamp khi upload lại. Queue analytics không được trì hoãn việc lưu draft hoặc transaction state.

### 5.8. App update giữa experiment

User có thể update binary khi experiment đang chạy. App mới có thể hỗ trợ variant B, app cũ chỉ hỗ trợ A. Eligibility/capability config cần đưa app cũ về baseline hoặc exclude trước exposure. Assignment history cần được giữ; không tự re-randomize khi update.

### 5.9. Store release skew

Android staged rollout và iOS phased/manual release khiến cohort eligible thay đổi theo thời gian. Phân tích theo platform/app version/build; không gộp mù nếu treatment chỉ có ở một số builds. Experiment start date không đồng nghĩa mọi user bắt đầu cùng ngày.

### 5.10. Clock, timezone và time windows

Start/end experiment nên được đánh giá theo server UTC; client local clock có thể sai. Event time lưu UTC; duration tính bằng monotonic clock. Không để user chỉnh clock để kéo dài trial, thay eligibility hoặc làm exposure/outcome rơi sai cửa sổ.

### 5.11. Logout/account switch

Khi user logout giữa onboarding/paywall, xóa hoặc cô lập account-scoped state theo policy nhưng không xóa transaction cần reconcile. Installation-level assignment có thể vẫn tồn tại; account-level assignment không được rò sang account khác. Khi login, resolve identity merge rõ ràng trước khi hiển thị variant.

### 5.12. Reinstall và restore

Reinstall có thể tạo installation ID mới; backup/restore có thể khôi phục một phần app state. Nếu assignment phải ổn định qua reinstall, cần account mapping hoặc server-side assignment. Không dựa vào local storage một mình để đảm bảo stable user assignment.

### 5.13. Offline-first onboarding

Onboarding có thể cho xem nội dung tĩnh khi offline; step progress được lưu local và event queue gửi sau. Nếu một bước cần backend eligibility/consent verification, không giả hoàn tất chỉ vì UI chuyển màn. Config stale phải tuân TTL/fallback; không tải paywall terms cũ để tạo purchase.

### 5.14. Lifecycle test bắt buộc

Test rotate/resize, Activity recreation, process kill, background/foreground, force quit, scene switch, network loss, account switch và update. Với paywall, test cả khi store sheet đang mở và callback đến sau navigation. Chỉ test flow liên tục foreground là chưa đủ.

## 6. Paywall, billing và entitlement source of truth

### 6.1. Paywall impression không phải purchase

Phân biệt paywall exposure, product selection, purchase initiation, store transaction, verified purchase, entitlement active và refund/revocation. CTA tap hoặc store sheet open không chứng minh tiền đã thu. Gross revenue không thể tính từ số lần bấm nút.

### 6.2. Store product metadata là nguồn thông tin giá

Hiển thị localized price, currency, billing period, trial duration, renewal terms và eligibility từ product metadata phù hợp store. Không hardcode giá trong remote config nếu nó có thể lệch catalog/store region. Experiment có thể đổi layout/copy nhưng phải giữ terms chính xác và dễ nhìn.

### 6.3. Google Play Billing

Android app dùng Google Play Billing Library theo phiên bản và policy hỗ trợ; xử lý product details, purchase states, pending transactions, acknowledgement/consumption theo product type và backend verification. Purchase callback trên thiết bị chưa thay server verification. Theo dõi billing response codes và library version.

### 6.4. Apple StoreKit

iOS dùng StoreKit API phù hợp deployment target, product metadata, transaction updates và subscription status. StoreKit 2 transaction verification/updates có semantics riêng; nếu còn hỗ trợ OS/app cũ, cần compatibility path rõ. Không trộn callbacks của StoreKit versions mà không xác định source of truth.

### 6.5. Backend entitlement

Backend nên xác minh receipt/transaction hoặc nhận server notifications hợp lệ, lưu transaction IDs/original transaction IDs và trạng thái entitlement theo user/account. App đọc entitlement từ API có thẩm quyền; không chỉ tin local boolean `isPremium=true`. Nếu verification pending, hiển thị pending/restore flow đúng.

### 6.6. Purchase state machine

~~~mermaid
stateDiagram-v2
    [*] --> NotStarted
    NotStarted --> Initiated
    Initiated --> Pending: store pending
    Initiated --> Purchased: verified transaction
    Initiated --> Cancelled: user cancelled
    Initiated --> Failed: store error
    Pending --> Purchased: transaction verified
    Pending --> Failed: terminal failure
    Purchased --> Entitled: backend grants entitlement
    Entitled --> Revoked: refund / revoke / expiry
    Entitled --> Expired: subscription expires
    Cancelled --> [*]
    Failed --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

State machine minh họa; subscription renewals, grace periods, billing retry, upgrade/downgrade và family sharing cần thêm states theo product/store rules. UI không tự chuyển Entitled chỉ vì purchase sheet đóng.

### 6.7. Purchase attempt ID và transaction ID

Purchase attempt ID định danh lần user bắt đầu flow; store transaction ID định danh giao dịch store; original transaction ID có thể liên kết chuỗi subscription. Chúng không thay thế experiment ID hoặc exposure ID. Không dùng một ID cho mọi mục đích.

### 6.8. Duplicate callbacks và idempotency

Store transaction update có thể được nhận lại hoặc xử lý ở nhiều nơi. Backend phải idempotent theo store transaction identity; client không grant entitlement hai lần. Analytics dedupe event ID nhưng không được loại mất các lifecycle updates khác nhau như renewal/refund.

### 6.9. Restore purchases

Restore flow phải hoạt động bất kể experiment đã dừng hoặc user không còn eligible. Không chặn restore bằng paywall variant, không tính restore là new purchase nếu transaction cũ. Ghi restore attempt và entitlement reconciliation riêng.

### 6.10. Pending transaction

Payment có thể pending do phương thức thanh toán/parent approval hoặc store state. Không báo purchase thành công hoặc thất bại sớm; hiển thị trạng thái pending và reconcile khi store/backend update. User có thể rời app; transaction state phải bền và gắn account đúng.

### 6.11. Billing error taxonomy

Tách user cancellation, item unavailable, billing unavailable, network, developer/configuration error, pending, already owned, account issue và verification failure. Chỉ retry categories được định nghĩa; không lặp store sheet sau user cancel. Error rate là guardrail riêng vì experiment paywall có thể vô tình tạo product IDs/config sai.

### 6.12. Revenue metric

Xác định gross vs net revenue, currency conversion, tax/fees, trial, introductory offers, renewals và refunds. Dùng transaction amount/currency có nguồn tin cậy; nếu quy đổi, ghi FX source/date. Không cộng event client “purchase_success” với server transaction event như hai giao dịch khác nhau.

### 6.13. Trial conversion

Trial start, trial eligible, trial end, billing retry, paid conversion và cancellation trước renewal là các trạng thái khác nhau. Cần cohort follow-up đủ lâu để quan sát trial-to-paid. Không so trial starts tuần này với paid conversions của cohort cũ mà không cohort analysis.

### 6.14. Subscription lifecycle

Renewal, grace period, billing retry, pause, cancellation, expiration, refund và revocation có thể đến muộn hoặc out of order. Backend nên reconcile transaction state theo store event/version/time semantics. Client app có thể offline; entitlement display cần expiry/cache policy an toàn.

### 6.15. Experiment không thay đổi nghĩa vụ support

User ở variant nào cũng phải thấy manage subscription, restore purchases, terms, privacy và support path phù hợp. Khi experiment kết thúc, user đã mua vẫn giữ entitlement theo transaction; không reset subscription hoặc đổi terms retroactively.

## 7. Refund, cancellation và chargeback guardrails

### 7.1. Phân biệt refund, cancellation và revocation

- **Refund:** giao dịch đã thanh toán được hoàn lại toàn bộ/một phần theo store/payment provider.
- **Cancellation:** user tắt auto-renew hoặc hủy gói tương lai; entitlement có thể còn hiệu lực đến cuối kỳ.
- **Revocation:** entitlement bị thu hồi theo trạng thái giao dịch/policy, ví dụ refund hoặc revoke event.
- **Expiration:** thời hạn entitlement kết thúc.
- **Chargeback/dispute:** tranh chấp thanh toán qua provider; có thể có lifecycle riêng.

Không gộp tất cả thành một event `subscription_cancelled`. Metric refund phải xác định numerator chính xác.

### 7.2. Refund rate cần denominator rõ

Một cách tính cohort-based:

\[
\text{Refund rate} =
\frac{\text{Số giao dịch đã được refund trong cửa sổ quan sát}}
{\text{Số giao dịch eligible trong cùng cohort}}
\]

Có thể tính theo transaction count, paid users hoặc gross amount refunded; các chỉ số trả lời câu hỏi khác nhau. Ghi unit, time window, partial refund handling và attribution rule.

### 7.3. Refund có độ trễ

Refund có thể xảy ra nhiều ngày sau purchase. Nếu experiment kết thúc ngay sau khi mua, refund guardrail chưa mature. Định nghĩa follow-up window theo business/store policy và report “immature cohort” riêng. Không coi chưa thấy refund là bằng chứng refund rate bằng 0.

### 7.4. Cancellation sớm là leading indicator

Cancellation trước renewal có thể xuất hiện sớm hơn refund. Theo dõi cancellation within 24h/7d hoặc trước lần renewal đầu, nhưng nêu rõ đây là proxy, không phải refund. Không tự động suy user không hài lòng chỉ từ cancellation; có thể đổi nhu cầu hoặc quản lý chi phí.

### 7.5. Partial refund và multiple transactions

Một subscription có thể có nhiều renewal transactions và partial refunds. Chọn đơn vị transaction hoặc subscription lineage. Không đếm một refund event nhiều lần khi store notification retry. Dùng transaction IDs, event IDs và canonical status history.

### 7.6. Store notifications và reconciliation

Apple/Google server notifications có thể đến trễ, retry hoặc out of order. Backend xác minh authenticity, deduplicate event delivery, fetch canonical transaction/subscription state khi cần và ghi state transition. Không chỉ dựa vào client callback để tính refund.

### 7.7. Refund reason không phải lúc nào cũng có

Không giả mọi refund có reason chuẩn hóa hoặc được cung cấp cho app. Nếu có reason/category, dùng nguồn hợp pháp và privacy-safe; không suy luận từ user support message thành store refund reason. Báo rõ missingness.

### 7.8. Guardrail theo variant

Theo dõi refund/cancellation theo variant được gán và exposure rule đã đăng ký, không gán transaction vào variant hiện tại nếu user đã thấy paywall variant khác. Dùng assignment/exposure snapshot của transaction journey. Nếu user đổi account/thiết bị, identity resolution phải theo policy.

### 7.9. Refund guardrail có ngưỡng dừng

Đặt threshold và minimum evidence trước khi chạy, ví dụ refund rate không được vượt control quá delta đã định hoặc absolute ceiling. Với rare events, cần confidence interval và đủ transaction count; không dừng chỉ vì một refund nếu không có safety severity đặc biệt. Security/legal breach là ngoại lệ cần dừng ngay theo policy.

### 7.10. Support contacts và complaints

Theo dõi support contacts liên quan giá, trial, auto-renew, restore, refund và billing errors trên cùng cohort. Chuẩn hóa taxonomy và deduplicate ticket/event. Không tự động phân loại sentiment từ nội dung nhạy cảm nếu chưa có privacy/legal basis.

### 7.11. Refund không nên được “tối ưu hóa xuống” bằng cách gây khó hủy

Không ẩn đường dẫn manage/cancel, dùng dark patterns hoặc làm thông tin renewal khó đọc để giảm refund. Guardrail bảo vệ user và trust; trải nghiệm rõ ràng có thể giảm khiếu nại dài hạn dù conversion ngắn hạn thấp hơn.

### 7.12. Refund report cần maturity label

Mỗi dashboard cohort nên hiển thị purchase cohort date, age, follow-up window coverage và data completeness. Ví dụ “refund rate 0.4%, cohort mới chỉ quan sát 2 ngày trên cửa sổ 30 ngày” không thể so trực tiếp với cohort đã mature đủ 30 ngày.

## 8. Guardrail về crash, ANR và stability

### 8.1. Crash guardrail là điều kiện an toàn

Một variant không được coi là thành công nếu conversion tăng nhưng crash tăng vượt ngưỡng. Crash có thể khiến user mất draft, không hoàn tất purchase, mất dữ liệu hoặc không thể mở app. Guardrail phải được theo dõi song song với primary metric.

### 8.2. Crash-free sessions và crash rate khác nhau

Ví dụ:

\[
\text{Crash-free session rate} =
\frac{\text{Sessions không có crash}}
{\text{Eligible sessions}}
\]

\[
\text{Crash rate per session} =
\frac{\text{Sessions có ít nhất một crash}}
{\text{Eligible sessions}}
\]

Có thể dùng crash events per 1,000 sessions hoặc crash-affected users per active users. Phải nêu denominator và dedupe rule; crash count thô tăng có thể chỉ vì traffic tăng.

### 8.3. Android ANR guardrail

Theo dõi ANR rate/ANR-affected users và Android Vitals theo app version/device cohort. ANR khác crash; app có thể không phản hồi nhưng process vẫn tồn tại. Onboarding/paywall có thể vô tình làm main thread chờ network, billing, database hoặc heavy rendering. Phân tích theo OS/API, device class và variant.

### 8.4. iOS hang/watchdog guardrail

Theo dõi hangs, watchdog terminations, launch time và crash reports phù hợp với telemetry stack. iOS không dùng cùng định nghĩa ANR như Android. Không cộng raw Android ANR và iOS hang vào một numerator không chuẩn hóa; báo theo platform rồi tổng hợp bằng định nghĩa tương thích.

### 8.5. Crash-free users và sessions

Crash-free users đo tỷ lệ người dùng không gặp crash trong cửa sổ; crash-free sessions đo session. Một user có thể có nhiều sessions. Ghi rõ unit, session definition và app lifecycle. So sánh cùng cohort/time window; không trộn users với sessions.

### 8.6. Stability theo variant và build

Phân rã crash/ANR theo experiment ID, variant, app version, build, OS version, device class, screen/feature và release channel. Nếu variant B chỉ có trên build mới, cần tách effect của build với effect của treatment. Không gán crash vào B nếu app không ghi được assignment/exposure context.

### 8.7. Crash attribution

Crash xảy ra sau exposure không tự động do variant gây ra. Kiểm stack trace, breadcrumb, feature screen, time from exposure, app build, common SDK changes và control cohort. Attribution là giả thuyết cho tới khi evidence cho thấy causal relationship. Dùng crash fingerprint/symbolication đúng build.

### 8.8. Guardrail threshold và confidence

Đặt absolute threshold và relative degradation threshold. Ví dụ crash-free session rate không được giảm quá 0.2 percentage point so với control, hoặc crash-affected session rate không được tăng quá ngưỡng đã định. Ngưỡng thực tế cần baseline, volume, risk appetite và confidence interval; con số minh họa không phải chuẩn chung.

### 8.9. Crash alert không chờ statistical significance nếu nghiêm trọng

Một crash lặp lại làm app không mở được, data corruption hoặc security issue có thể cần kill switch ngay, dù sample nhỏ. Safety response khác với kết luận efficacy. Ghi rõ emergency stop criteria và người có quyền kích hoạt.

### 8.10. Startup, latency và jank guardrails

Onboarding/paywall có thể thêm remote config fetch, SDK initialization, image assets, product lookup hoặc analytics calls. Theo dõi cold-start time, screen render latency, frame jank, ANR/hang, memory và network failure. Không để experiment làm tăng time-to-interactive đáng kể.

### 8.11. Billing errors là guardrail

Theo dõi product unavailable, billing unavailable, purchase initiation failure, pending transaction stuck, verification failure, restore failure và entitlement mismatch. Một paywall variant có thể tăng CTA taps nhưng product ID/offer mapping sai. Guardrail phải đo transaction completion, không chỉ tap.

### 8.12. Data loss và state corruption

Onboarding/paywall experiment không được làm mất onboarding progress, local drafts, pending operations hoặc entitlement. Theo dõi app termination giữa flow, state restoration failures, duplicate operation, orphaned purchase và cross-account cache. Một sự cố data loss cần safety stop dù crash metric không tăng.

### 8.13. Privacy/security guardrails

Theo dõi consent violations, unauthorized access, config exposure và sensitive event logging qua security monitoring phù hợp. Không gửi thông tin payment/token vào analytics. Nếu phát hiện lộ dữ liệu hoặc vi phạm policy, dừng treatment và theo incident response, không chờ hết experiment.

### 8.14. Guardrail dashboard

| Nhóm | Metric gợi ý | Phân rã tối thiểu |
| --- | --- | --- |
| Stability | Crash-free sessions/users, crash-affected sessions | Platform, build, OS, variant |
| Android responsiveness | ANR rate/affected users | API level, device class, build |
| iOS responsiveness | Hang/watchdog/launch metrics | OS, device class, build |
| Performance | Startup, screen latency, jank, memory | Variant, screen, build |
| Billing | Purchase failures, pending stuck, verification errors | Store, product, platform, variant |
| Trust | Refund, early cancellation, support contacts | Purchase cohort, variant, maturity |
| Data integrity | Lost draft, duplicate purchase/report, entitlement mismatch | Operation type, platform, build |

### 8.15. Crash guardrail không thay crash triage

Dashboard cho biết tỷ lệ tăng; crash report, symbolication, traces và reproduction tìm nguyên nhân. Khi alert, lưu exact build/symbols, freeze rollout nếu cần và điều tra theo runbook. Không kết luận variant xấu chỉ từ một spike chưa kiểm data quality; cũng không bỏ qua safety signal vì chưa đủ statistical power.

## 9. Metric design và phân tích funnel

### 9.1. Metric contract

Mỗi metric cần có:

- Tên và câu hỏi sản phẩm.
- Numerator, denominator và unit.
- Population/eligibility và attribution rule.
- Event source và schema version.
- Time window, timezone và maturity.
- Deduplication/identity resolution.
- Inclusion/exclusion và missing-data policy.
- Owner, dashboard và decision threshold.

Nếu hai analyst tính cùng tên “conversion” mà denominator khác nhau, experiment review không có ý nghĩa.

### 9.2. Onboarding completion

Một định nghĩa ví dụ: số eligible assigned users hoàn tất bước cuối trong 24 giờ kể từ assignment, chia tổng eligible assigned users. Nếu muốn đo hiệu quả trải nghiệm đã xem, có thể định nghĩa exposure-based completion riêng. Không trộn các denominator này trong cùng chart.

### 9.3. Paywall conversion

Một số metric thường dùng:

- Paywall exposure → purchase initiated.
- Paywall exposure → verified first purchase.
- Eligible assigned user → verified first purchase (ITT).
- Trial started → paid conversion sau trial window.
- Gross/net revenue per eligible user trong cửa sổ định trước.

Đặt tên rõ “exposure-to-paid” hay “assignment-to-paid”; không chỉ ghi “conversion rate”.

### 9.4. Retention

D1/D7/D30 retention cần định nghĩa active event, timezone/day boundary, install cohort và identity. Onboarding experiment có thể làm thay đổi event eligibility hoặc analytics consent; kiểm event completeness trước khi kết luận retention tăng. Retention không nên chỉ là app open nếu app có background opens không phải user activity.

### 9.5. Revenue per user

Revenue per eligible assigned user có thể phù hợp ITT; revenue per purchaser trả lời câu hỏi conditional khác. Nêu gross/net, currency, refunds, trial, renewals, taxes/fees và attribution window. Outliers/whales làm mean biến động; có thể báo distribution/quantiles và sensitivity analysis.

### 9.6. Time-to-complete

Đo thời gian từ flow start đến completion; xử lý censoring với user chưa hoàn tất. Không loại user chưa xong mà không nêu, vì điều đó có thể làm variant chậm trông tốt hơn. Dùng event time/monotonic durations hợp lý và định nghĩa timeout window.

### 9.7. Funnel drop-off

Funnel step phải theo thứ tự và user/unit identity; event retry không tăng step count. Nếu user có thể quay lại bước trước, định nghĩa unique progression hay total attempts. Báo cả absolute counts và rates; sample nhỏ ở bước cuối có uncertainty cao.

### 9.8. Metric hierarchy

Chọn một primary metric, một số secondary metrics và guardrails. Primary metric quyết định efficacy; secondary giúp giải thích mechanism; guardrails bảo vệ safety/quality. Không nâng secondary metric thành primary sau khi thấy nó có significance.

### 9.9. Leading và lagging indicators

CTA tap, product view và trial start là leading indicators; paid renewal, refund, retention và lifetime value là lagging outcomes. Leading indicators hữu ích để phát hiện sớm nhưng không thay outcome cuối. Paywall experiment cần follow-up sau purchase.

### 9.10. Cohort maturity

Không so cohort có cửa sổ quan sát khác nhau. Trial-to-paid cần đợi hết trial/processing window; refund cần đủ follow-up. Dashboard nên đánh dấu immature, partially observed hoặc mature. Báo interim metrics tách khỏi final decision.

### 9.11. Platform-specific metrics

Crash/ANR/hang và billing failures có định nghĩa/tooling khác Android/iOS. Phân tích từng platform trước, rồi tổng hợp theo weighting/estimand định trước. Không để volume Android lớn che regression nghiêm trọng ở iOS hoặc ngược lại.

### 9.12. Missing events

App kill, offline queue loss, consent restriction, SDK initialization failure và OS background limit có thể làm mất events. Kiểm event delivery rate và reconciliation với server transactions. Missing exposure không được tự gán từ assignment; missing purchase client event có thể đối chiếu server receipt.

### 9.13. Denominator drift

Population có thể đổi do store release, app version eligibility, country availability hoặc feature flag. Ghi eligible count theo ngày/platform/build. Nếu denominator thay đổi, phân tích cohort và SRM; không so raw totals khi traffic khác nhau.

### 9.14. Metric definitions phải version hóa

Nếu thay định nghĩa active user, onboarding complete hoặc refund window giữa experiment, tạo metric version và ghi thời điểm. Không tính lại historical report âm thầm rồi so với dashboard cũ.

## 10. Statistical design và đọc kết quả

### 10.1. Randomization trước, outcome sau

Assignment phải độc lập với outcome. Không gán variant dựa vào user có khả năng mua, device performance hoặc hành vi xảy ra sau exposure trừ khi đó là eligibility được đăng ký trước. Điều kiện hậu-treatment gây selection bias.

### 10.2. Sample size và minimum detectable effect

Trước launch, ước lượng baseline rate, minimum detectable effect (MDE), significance level, power và allocation ratio. Với binary conversion, sample size phụ thuộc baseline và effect nhỏ nhất muốn phát hiện. Không chọn duration tùy ý rồi kết luận “không khác biệt” khi sample quá nhỏ.

### 10.3. Power và false positives

Power là xác suất phát hiện effect thật có cỡ đã định theo assumptions; significance threshold kiểm soát false positive theo design. Nhiều metrics/segments/experiments làm tăng multiple-comparison risk. Đăng ký primary metric và analysis plan trước khi nhìn kết quả.

### 10.4. Không peek rồi dừng tùy ý

Xem dashboard hàng ngày để phát hiện safety incident là cần thiết; nhưng dừng efficacy test ngay khi p-value lần đầu dưới ngưỡng có thể làm false positives tăng. Dùng fixed-horizon hoặc sequential testing method đã định trước; emergency safety stop là quy trình riêng.

### 10.5. Confidence interval và effect size

Báo absolute difference, relative lift và confidence interval. Một uplift 2% tương đối có thể chỉ là 0.1 percentage point tuyệt đối; business impact phụ thuộc baseline/volume. Không chỉ báo p-value hoặc màu xanh/đỏ.

### 10.6. Sample Ratio Mismatch

So observed assignment counts với allocation kỳ vọng trong eligible population. Kiểm SRM theo platform/build/country/time. Nếu có mismatch, kiểm assignment service, client support, event loss, identity merge và eligibility. Không diễn giải outcome cho tới khi nguyên nhân được giải thích.

### 10.7. Clustered observations

Nếu randomize theo account nhưng có nhiều devices/sessions per account, không coi mọi session là độc lập. Phân tích theo unit randomization hoặc dùng phương pháp phù hợp clustering. Nếu randomize theo workspace/team, interference giữa members cần được tính trong design/sample size.

### 10.8. Repeated exposure

Một user có thể thấy paywall nhiều lần. Định nghĩa first exposure, repeated impressions và attribution window trước. Primary analysis có thể dùng first eligible exposure per unit; secondary có thể phân tích frequency. Không đếm mỗi screen render thành một independent user.

### 10.9. Novelty và learning effects

Người dùng mới có thể phản ứng khác user quen; thay đổi onboarding tạo novelty. Theo dõi cohort theo thời gian và phân biệt first-session behavior với longer-term retention. Không kéo dài experiment vô hạn để chờ kết quả mong muốn; duration theo protocol.

### 10.10. Heterogeneous treatment effects

Effect có thể khác theo platform, app version, country hoặc new/returning users. Phân tích subgroup nên được pre-specify hoặc gắn nhãn exploratory; kiểm multiple comparisons và sample sizes. Không chọn subgroup thắng sau khi xem hàng chục cuts rồi tuyên bố general winner.

### 10.11. Covariate balance

So sánh các baseline covariates quan trọng giữa variants: platform, app version, country, acquisition channel hoặc prior activity nếu hợp pháp/available. Randomization không bảo đảm mọi sample nhỏ cân bằng hoàn hảo, nhưng chênh lệch bất thường có thể báo bug hoặc SRM.

### 10.12. CUPED và variance reduction

Covariate adjustment/CUPED có thể giảm variance nếu dùng pre-treatment covariate liên quan outcome và được định nghĩa trước. Không dùng biến bị treatment ảnh hưởng làm covariate điều chỉnh primary effect. Nếu triển khai, data team phải xác nhận estimator và assumptions.

### 10.13. Bayesian và sequential approaches

Bayesian posterior hoặc sequential methods có thể hỗ trợ quyết định liên tục nếu prior/model/stopping rule được đăng ký và kiểm tra. Không diễn giải “probability B better” mà bỏ qua prior, practical significance, guardrails và uncertainty. Phương pháp thống kê phải phù hợp với randomization và data collection.

### 10.14. Missingness và censoring

User chưa tới renewal/refund window là censored, không phải “không refund”. User không gửi analytics do consent/offline có missingness có thể khác giữa variants. Báo completeness và sensitivity; không impute missing outcome thành success hoặc zero một cách tùy tiện.

### 10.15. Practical significance

Một effect có statistical significance nhưng nhỏ hơn chi phí triển khai/maintenance hoặc không vượt threshold product value có thể không đáng ship. Ngược lại, effect chưa significant nhưng safety signal rõ cần investigation. Quyết định gồm effect size, interval, guardrails, cost và strategy.

### 10.16. Phân biệt “không có bằng chứng” với “bằng chứng không có effect”

Nếu interval rộng bao gồm cả lợi ích lớn và tổn hại lớn, kết quả inconclusive. Nếu interval đủ hẹp quanh zero và loại trừ MDE đáng quan tâm, mới có bằng chứng không có practical effect lớn. Không nói “hai variant như nhau” chỉ vì p-value > threshold.

## 11. Phát hành experiment an toàn trên Android và iOS

### 11.1. Phân biệt binary rollout và variant allocation

Binary rollout quyết định app/build hoặc capability có được bật cho cohort hay không; variant allocation quyết định eligible units nhận A/B. Hai lớp có thể cùng tồn tại:

~~~text
All installs
  -> supported app version?
     -> no: baseline / not eligible
     -> yes: rollout cohort?
        -> no: baseline
        -> yes: experiment eligibility
           -> random assignment A/B
~~~

Ghi cả rollout gate và experiment assignment. Nếu 50% install được rollout và 50/50 trong cohort đó, tỷ lệ toàn bộ install thấy B không phải 50%.

### 11.2. Canary config trước khi mở traffic

Validate config schema, product IDs, supported app versions, variant rendering và event pipeline trong internal/test cohort. Sau đó rollout config nhỏ, kiểm logs/crash/billing và SRM trước khi mở population rộng. Không dùng test accounts lẫn production analytics population.

### 11.3. App Store/Play release cadence

Một app version có thể chưa đến tất cả user; staged rollout có thể pause; iOS review có thể trì hoãn. Định nghĩa supported version range và eligibility dựa capabilities. Dashboard cần breakdown build/platform và ghi tỷ lệ population chưa được hỗ trợ.

### 11.4. Version-specific fallback

App version cũ không hiểu variant B phải nhận baseline hoặc bị loại khỏi experiment trước exposure. Không để server gửi config mới rồi client cũ silently ignore một phần fields nhưng vẫn ghi exposure B. Config validation và capability negotiation cần fail closed.

### 11.5. Remote kill switch

Kill switch nên có:

- Scope: experiment/variant/platform/build.
- Owner và quyền kích hoạt.
- Reason code và timestamp.
- Fallback behavior đã test.
- Cached-config expiry/refresh behavior.
- Audit log và alert.

Nếu user offline, app có thể chưa nhận kill switch ngay; giới hạn TTL và chọn safe baseline cho config hết hạn. Với transaction đang pending, tiếp tục reconcile; không hủy purchase.

### 11.6. Emergency stop criteria

Dừng ngay theo incident policy nếu có data corruption/loss, unauthorized access, lộ privacy data, sai giá/terms, purchase entitlement sai hoặc crash khiến app không dùng được trên cohort quan trọng. Không chờ significance test. Với guardrail degradation nhỏ hơn, dùng threshold/sample rule đã đăng ký.

### 11.7. Rollback không xóa assignment history

Khi dừng experiment, giữ assignment/exposure logs để phân tích. Ngừng exposure mới, phục vụ baseline hoặc safe variant và giữ transaction/entitlement state. Không xóa cohort history vì điều đó phá audit và phân tích impact.

### 11.8. Config rollback tương thích app cũ

Rollback payload phải được app versions đang cài hiểu. Không rollback schema version bằng cách gửi field set không tương thích. Duy trì baseline config tương thích và test cache/TTL; có thể cần version-specific fallback.

### 11.9. Release notes và support readiness

Support cần biết experiment ID, cohort rules, variant behavior, terms, troubleshooting và rollback path nhưng không cần truy cập raw user identifiers. Nếu user hỏi vì sao thấy màn khác, support có thể tra assignment pseudonymous theo quyền và giải thích theo policy.

### 11.10. Monitor sau khi đóng

Đóng exposure mới không đồng nghĩa outcome đã hoàn tất. Chờ purchase, trial, refund và retention windows mature; tiếp tục theo dõi transaction lifecycle và crash/ANR của các builds còn đang chạy. Ghi ngày data freeze và analysis snapshot.

## 12. Kiến trúc dịch vụ assignment và config

### 12.1. Assignment authority

Chọn một nơi làm assignment authority: server-side service, SDK provider hoặc client deterministic bucketing. Dù chọn cách nào, quy tắc phải ổn định và audit được. Nếu server assignment, client nhận signed/validated response; nếu client bucketing, cần cùng algorithm/salt và server verify khi ingest.

### 12.2. Assignment response

~~~json
{
  "experiment_id": "onboarding_flow_v3",
  "unit_type": "account",
  "unit_ref": "u-opaque-19",
  "variant_id": "B",
  "allocation_version": 4,
  "config_version": 17,
  "assigned_at": "2026-12-15T08:00:00Z",
  "eligible": true,
  "expires_at": "2027-01-15T00:00:00Z"
}
~~~

Response minh họa; unit_ref phải là opaque pseudonymous reference, không phải raw account ID. Client lưu snapshot có validation và không tự sửa variant.

### 12.3. Assignment service không nên phụ thuộc UI

Assignment có thể được xác định trước khi screen mở; UI chỉ consume snapshot. Điều này giúp navigation/recomposition không random lại. Tuy nhiên không ghi exposure cho đến khi treatment thật sự visible theo rule.

### 12.4. Deterministic bucketing contract

Nếu nhiều clients phải tính bucket, định nghĩa chính xác byte encoding, Unicode normalization, hash algorithm/version, salt scope, bucket range, allocation rounding và behavior khi unit ID null. Có test vectors dùng cùng input/output trên Kotlin, Swift, Dart/TypeScript và backend. Không tự dùng language hashCode mặc định vì có thể không ổn định giữa runtime/version.

### 12.5. Sticky assignment store

Lưu mapping theo unit + experiment + allocation version; unique constraint ngăn hai assignment khác nhau cho cùng unit. Khi identity merge, có explicit resolution event. Nếu local store reset, fetch lại assignment authority; không tự random khác.

### 12.6. Config service và CDN cache

Config có thể cache qua CDN nhưng cần cache key theo app/platform/capability/market nếu payload khác nhau. Ghi config hash/version; đảm bảo cache invalidation không khiến app nhận một payload cũ sau kill switch. Không đưa user-specific assignment vào public cache shared giữa users.

### 12.7. Signed config và trust boundary

Nếu config có ảnh hưởng giá/feature/security, dùng authenticated transport và integrity/signature mechanism theo kiến trúc. Client validate schema, expiry và allowed fields. Không xem remote config là nơi cấp quyền nghiệp vụ; backend vẫn enforce ACL/entitlement.

### 12.8. Event ingestion pipeline

Client gửi events vào ingestion endpoint có auth/rate limits; pipeline validate schema, dedupe event ID, enrich build/config metadata và route analytics store. Server transaction events từ store/backend được giữ nguồn riêng và link với assignment/experiment. Không để client tự gửi amount/refund state mà backend tin tuyệt đối.

### 12.9. Event schema evolution

Schema registry định nghĩa version, required fields, enum compatibility và deprecation. Mobile app cũ có thể gửi schema cũ trong nhiều tháng. Ingestion phải support compatibility window; unknown required fields/errors cần quarantine/alert, không âm thầm drop toàn bộ.

### 12.10. Assignment/exposure audit log

Audit log nên có actor/system, experiment ID, allocation/config version, unit pseudonymous reference, variant, timestamp, reason và source. Access hạn chế; không cho analyst sửa assignment history để “sửa SRM”. Correction phải là event có audit.

### 12.11. Reconciliation job

Batch job đối chiếu assignment counts, exposure counts, transaction receipts, refunds/revocations và client event delivery. Phát hiện duplicate, missing events, orphan purchases và impossible transitions. Reconciliation không tự bịa exposure/purchase nếu không có authoritative evidence.

### 12.12. Data access và retention

Tách quyền Product/Analyst/Support/Engineering. Raw events có thể nhạy cảm hơn aggregated reports; retention/erasure theo policy. Pseudonymous ID vẫn có thể là personal data theo context. Không giữ assignment map vô thời hạn nếu không có legal/product basis.

### 12.13. Reliability và failure isolation

Nếu experiment service unavailable, app phải có baseline/safe config path. Nếu analytics ingestion unavailable, app vẫn phải hoạt động; queue event có giới hạn. Nếu billing verification unavailable, purchase state pending/reconcile; không grant entitlement giả. Tách availability của growth systems khỏi core app usability.

### 12.14. Architecture sketch

~~~mermaid
flowchart LR
    APP["Android / iOS app"] --> ELIG["Eligibility + capability"]
    ELIG --> ASSIGN["Assignment authority"]
    ASSIGN --> SNAP["Sticky assignment + config snapshot"]
    SNAP --> UI["Onboarding / Paywall UI"]
    UI --> EXP["Exposure event"]
    UI --> STORE["Play Billing / StoreKit"]
    STORE --> VERIFY["Backend transaction verification"]
    VERIFY --> ENT["Entitlement + receipt"]
    APP --> INGEST["Event ingestion"]
    EXP --> INGEST
    ENT --> INGEST
    INGEST --> DATA["Experiment warehouse"]
    DATA --> DASH["Metrics + guardrails + SRM"]
    DASH --> DECIDE["Continue / stop / ship / rollback"]
~~~

Sơ đồ thể hiện các nguồn khác nhau. Client exposure là nguồn cho view; store/backend verified transaction là nguồn cho purchase/refund; assignment authority là nguồn cho group. Warehouse phải giữ lineage để phân biệt chúng.

## 13. Platform-specific implementation và SDK integration

### 13.1. Android integration

Android client cần ghi app versionName/versionCode, target SDK, OS/API level, device class, build flavor và billing library version. Config có thể được tải trong repository/application scope, assignment được lưu bền theo unit policy, exposure phát khi screen visible và events đi qua bounded queue. Không gọi remote config đồng bộ trên main thread.

### 13.2. iOS integration

iOS client ghi CFBundleShortVersionString/build, deployment target/OS version, device class, StoreKit path và scene context cần thiết. Config snapshot phải survive app/scene recreation theo policy. StoreKit transaction updates có thể đến ngoài paywall screen; xử lý trong transaction service/repository và link tới experiment context phù hợp.

### 13.3. Flutter

Flutter có thể dùng shared Dart experiment client; platform-specific billing/purchase plugin và lifecycle callbacks cần version/capability tracking. Không phát exposure từ widget build vì build có thể chạy nhiều lần. Dùng lifecycle/state transition và visible event guard; giữ assignment snapshot ngoài widget ephemeral state.

### 13.4. React Native

React Native có thể dùng shared JS experiment layer, nhưng app state, native purchase modules và event emitter lifecycle cần quản lý. Hook/effect remount hoặc navigation focus có thể phát duplicate exposure. Deduplicate theo event key/policy; test Hermes release bundle, native billing plugin và app resume.

### 13.5. Kotlin Multiplatform

KMP có thể chia sẻ assignment model, hashing contract, metric definitions và domain state; native Android/iOS adapters chịu config fetch, secure persistence, billing SDK và lifecycle. Common code không nên tự giả cùng StoreKit/Play Billing semantics. Contract tests dùng chung vectors và platform integration tests riêng.

### 13.6. Native Kotlin/Swift

Native app có thể đặt assignment/config trong repository/service và inject snapshot vào Compose/SwiftUI. Không tạo random assignment trong composable/body. State holder giữ flow snapshot; screen reports exposure qua explicit lifecycle/visibility event. Unit tests kiểm sticky mapping; UI tests kiểm screen visibility/dedup.

### 13.7. Stable hash minh họa

~~~kotlin
fun bucket(
    experimentId: String,
    salt: String,
    unitId: String
): Int {
    val input = "$experimentId:$salt:$unitId"
    val digest = sha256(input.toByteArray(Charsets.UTF_8))
    val first64 = readUnsigned64BigEndian(digest)
    return (first64 % 10_000UL).toInt()
}
~~~

Đây là pseudocode Kotlin; `sha256` và `readUnsigned64BigEndian` là helper cần implement/test. Cần chốt canonical encoding, delimiter escaping, Unicode normalization, unsigned integer handling và test vectors; code snippet không tự tạo một chuẩn cross-language. Nếu backend cấp assignment, client không cần tự hash.

### 13.8. Cross-language test vectors

~~~json
[
  {
    "experiment_id": "onboarding_v3",
    "salt": "alloc-4",
    "unit_id": "opaque-001",
    "expected_bucket": 1842
  },
  {
    "experiment_id": "paywall_v2",
    "salt": "alloc-2",
    "unit_id": "opaque-002",
    "expected_bucket": 7310
  }
]
~~~

Các bucket trong ví dụ là fixture giả, không phải output của hàm hash phía trên. Khi triển khai, tính expected values bằng một reference implementation được review rồi cố định vào test vectors; không copy các con số minh họa này làm test pass.

### 13.9. Config validation

~~~typescript
type VariantConfig = {
  variantId: string;
  flowId: string;
};

type ExperimentSnapshot = {
  experimentId: string;
  allocationVersion: number;
  configVersion: number;
  variant: VariantConfig;
  expiresAt: string;
};

function validateSnapshot(
  value: unknown,
  capabilities: Set<string>
): ExperimentSnapshot | null {
  // Validate schema, expiry, app/platform capability and allowed variant.
  // Return null to select the pre-defined safe baseline.
  return validateAgainstSchema(value, capabilities);
}
~~~

Ví dụ TypeScript pseudocode; `validateAgainstSchema` cần schema validator thực tế. Không cast JSON remote thành type mà bỏ qua runtime validation. Fallback phải được định nghĩa trước và không được bật variant không hỗ trợ.

### 13.10. Exposure deduplication

~~~text
exposure_key =
  hash(experiment_id, randomization_unit, variant_id, surface, exposure_policy_window)

if exposure_key has not been recorded:
    persist exposure event with stable event_id and occurred_at
    mark key recorded atomically
else:
    do not emit another exposure for the same policy window
~~~

Pseudo flow minh họa. Chọn policy window theo câu hỏi: first-ever exposure, first exposure per session hay repeated impression. Persist/dedup phải atomic để hai lifecycle callbacks không phát cùng exposure đồng thời.

### 13.11. Purchase event attribution

Purchase initiation có thể mang experiment/variant snapshot của paywall đã expose. Verified transaction được backend link tới account/transaction identity; nếu transaction đến muộn, dùng stored context và attribution window đã định. Không dùng current screen/current config lúc callback tới để gán variant hồi tố.

### 13.12. Analytics SDK không phải nguồn duy nhất

Analytics SDK có thể buffer/drop events, bị consent gate hoặc thay đổi schema. Với purchase/refund, reconcile bằng server/store transaction records. Với exposure, client event vẫn quan trọng vì backend không thể biết chắc UI đã hiển thị. So delivery completeness và không cộng trùng client/server events.

### 13.13. Performance budget

Assignment/config fetch không được block startup hoặc render critical screen. Cache snapshot; fetch async và áp dụng ở boundary flow phù hợp. Exposure logging nên lightweight, queue nhanh và không serialize payload lớn trên main thread. Đo startup/render latency và battery/network cost.

### 13.14. Capability fallback

Nếu billing SDK hoặc API capability không tương thích, không show paywall variant yêu cầu feature đó. Nếu config fetch lỗi, baseline. Nếu analytics consent absent, tuân consent; nếu transaction verification pending, pending state. Fallback phải test và được ghi như một outcome, không bị tính nhầm là variant A exposure.

## 14. Phân tích kết quả và quyết định ship

### 14.1. Kiểm data quality trước uplift

Trước khi đọc primary metric, kiểm:

- SRM và assignment consistency.
- Exposure delivery/dedup và eligibility counts.
- Event schema/version và missingness.
- App version/platform support mix.
- Transaction reconciliation và refund maturity.
- Crash/ANR telemetry completeness.
- Config snapshot/version và kill-switch history.

Nếu data quality không đạt, kết quả là inconclusive cho tới khi giải thích được.

### 14.2. ITT là phân tích chính khi assignment là randomization

Phân tích theo nhóm được gán ban đầu (intention-to-treat) giữ randomization. Không loại người chưa expose vì lý do xảy ra sau assignment nếu đó không phải rule đã định. Exposure-based/per-protocol có thể báo bổ sung nhưng phải ghi rõ estimand và bias risk.

### 14.3. Đọc effect cùng confidence interval

Báo absolute conversion difference, relative lift, interval, sample size và window. Ví dụ baseline 10.0%, variant 10.5% là +0.5 percentage point và +5% relative lift. Hai con số không thể thay thế nhau; interval cho biết độ bất định.

### 14.4. Guardrail gate

Trước khi ship, kiểm từng guardrail theo threshold/interval và platform. Nếu primary metric tốt nhưng crash-free rate vượt degradation threshold, billing errors tăng hoặc refund cohort immature, không tự động ship. Quyết định có thể tiếp tục holdout/follow-up hoặc rollback.

### 14.5. Platform heterogeneity

Báo Android và iOS riêng khi behavior/SDK/release khác. Nếu một platform tăng, platform kia giảm, pooled result có thể che issue. Pooled estimate cần weighting/stratification đã định; không lấy average conversion rates thô nếu sample sizes khác.

### 14.6. App version heterogeneity

Variant B chỉ hỗ trợ từ app version 5.4; user cũ thấy baseline. Báo effect theo eligible build cohort và tổng population theo rollout policy. Không gộp control của app cũ với treatment của app mới mà bỏ qua binary version effect.

### 14.7. Decision matrix

| Primary metric | Guardrails | Data quality | Hành động |
| --- | --- | --- | --- |
| Có lợi, practical | Đạt | Đạt, cohort mature | Có thể ship theo rollout plan |
| Có lợi | Crash/refund/billing breach | Bất kỳ | Stop/rollback, investigate |
| Inconclusive | Đạt | Đạt | Tiếp tục theo protocol hoặc kết luận inconclusive |
| Bất lợi | Đạt hoặc không | Đạt | Không ship; tìm hiểu mechanism nếu cần |
| Bất kỳ | Bất kỳ | SRM/missingness/attribution lỗi | Không kết luận efficacy |
| Có lợi | Refund cohort chưa mature | Đạt phần còn lại | Giữ decision pending follow-up |

### 14.8. Ship không có nghĩa bật 100% ngay

Sau khi chọn variant, progressive rollout có thể tiếp tục theo cohort và monitor guardrails. Giữ kill switch, version compatibility, fallback và support readiness. Nếu experiment treatment được giữ lại, chuyển từ experiment config sang product config có owner/version/maintenance plan.

### 14.9. Đóng experiment

Ghi end time, allocation/config version cuối, exposure cutoff, outcome windows, refund maturity date và analysis snapshot. Ngừng enrollment/exposure mới; giữ assignment history và transaction reconciliation. Không xóa config hoặc data trước khi cohort hoàn tất.

### 14.10. Experiment registry

Registry giữ brief, hypothesis, owner, randomization unit, allocation, variants, metric definitions, config versions, platforms/builds, start/end, stopping rules, results, decisions và follow-up. Nó giúp tránh chạy trùng experiment hoặc quên variant vẫn tồn tại trong app cũ.

### 14.11. Post-launch monitoring

Sau khi ship, so stability/conversion/refund/support metrics với experiment estimate. Real-world rollout có thể khác do seasonality, traffic mix, store versions và acquisition channels. Theo dõi drift và rollback criteria; không coi experiment result là bảo đảm lâu dài.

### 14.12. Học từ kết quả âm

Nếu variant không thắng, ghi hypothesis bị bác bỏ hay test chưa đủ power/data maturity. Phân tích funnel/guardrails theo pre-specified plan; không chọn subgroup sau hoc làm kết luận chính. Một experiment âm vẫn có thể phát hiện lỗi config, instrumentation hoặc platform compatibility.

## 15. Data quality, privacy và governance

### 15.1. Assignment ledger bất biến

Lưu assignment history append-only: experiment, unit reference, variant, allocation version, assigned_at, source và reason. Nếu cần correction, thêm correction event có audit; không update/delete lịch sử để làm counts khớp. Access tới ledger được giới hạn.

### 15.2. Exposure reconciliation

So số eligible assignments với exposure events theo variant/platform/build. Chênh lệch có thể là user chưa mở app, render failure, consent gate, offline event delay hoặc instrumentation bug. Không giả mọi assignment đều exposure; theo dõi lag và event delivery completeness.

### 15.3. Event dedupe

Dùng stable event ID và idempotent ingestion. Retry event upload giữ nguyên ID; duplicate deliveries được dedupe. Với repeated impressions, tạo event ID mới cho impression hợp lệ theo policy. Không dedupe chỉ bằng timestamp vì hai events hợp lệ có thể cùng millisecond.

### 15.4. Server-side transaction ledger

Purchase/refund/renewal cần canonical transaction records, store notification IDs, transaction IDs, original transaction lineage và verification state. Event analytics là projection; ledger giao dịch có thẩm quyền hơn client event. Reconcile client/server discrepancies theo policy.

### 15.5. Consent withdrawal

Khi user rút consent analytics, ngừng event collection theo policy, xóa/giới hạn dữ liệu nếu nghĩa vụ áp dụng và không tái bật khi app update. Assignment cần thiết cho core functionality phải được phân biệt với analytics profiling; privacy/legal owners xác nhận basis.

### 15.6. Pseudonymous identifiers

Opaque IDs không tự động là anonymous. Giới hạn khả năng link, không đưa raw IDs vào dashboards/logs, access-control mapping và retention. Tránh fingerprinting hoặc ghép advertising IDs để khôi phục stable assignment khi user đã reset/opt out.

### 15.7. Sensitive paywall data

Không ghi card/payment details, receipt raw, purchase token, account credentials hoặc transaction payload đầy đủ vào analytics logs. Lưu token/receipt theo secure backend policy; event analytics chỉ cần state/category/amount/currency ở mức hợp pháp và cần thiết.

### 15.8. Experiment config permissions

Chỉ role được ủy quyền mới tạo/sửa allocation, variant payload, price-related presentation hoặc kill switch. Dùng review/approval, audit log và separation of duties. Không để remote config endpoint công khai cho phép sửa experiment.

### 15.9. Auditability

Mỗi experiment phải có versioned brief, config snapshots, event schemas, metric SQL/logic, decision record và rollout history. Một analyst khác có thể tái lập báo cáo từ snapshot và definitions. Không chỉ lưu screenshot dashboard.

### 15.10. Data retention và erasure

Đặt retention theo data category: raw event, pseudonymous assignment, aggregate metric, transaction ledger và diagnostic logs. Tuân policy xóa/retention, legal obligations và store rules. Không xóa transaction record cần cho entitlement/accounting; không giữ raw analytics vô thời hạn.

### 15.11. Data quality alerts

Alert khi SRM, exposure/assignment ratio bất thường, event ingestion lag, schema rejection, duplicate rate, purchase reconciliation mismatch, missing refund updates hoặc crash telemetry drop. Alert cần owner, severity, dashboard và runbook.

### 15.12. Data quality scorecard

| Check | Expected behavior | Khi fail |
| --- | --- | --- |
| Assignment ratio | Gần allocation trong eligible population | Kiểm SRM |
| Exposure completeness | Có thể giải thích gap/lag | Kiểm render/event queue |
| Schema validity | Required fields đúng version | Quarantine/alert |
| Deduplication | Retry không nhân event | Kiểm event ID |
| Purchase reconciliation | Client/backend/store khớp theo policy | Hold revenue conclusion |
| Refund maturity | Cohort có follow-up coverage rõ | Mark immature |
| Stability telemetry | Coverage không đổi bất thường | Không so crash rate mù |

### 15.13. Governance review trước launch

Product, Mobile, Data, Backend/Billing, QA, Privacy/Legal và Support review theo scope. Với thay đổi paywall, xác nhận store product metadata, localized terms, cancellation/restore path và policy. Với onboarding permission, xác nhận least privilege, consent và fallback.

### 15.14. Không dùng experiment để né policy

Không tạo variant hiển thị giá/terms không đúng store metadata, xin quyền không cần, thu thập analytics trái consent hoặc che tính năng hủy/restore. Experiment phải tuân cùng tiêu chuẩn bảo mật, accessibility, privacy và consumer protection như production.

## 16. Ma trận 80 ca kiểm thử mobile experiment E01–E80

**E01–E80 là kế hoạch kiểm thử độc lập, chưa được chạy.** Mỗi ca reset experiment/assignment/transaction fixture riêng; không cộng dồn số liệu giữa các ca. Khi chạy thật, ghi app build, OS/device, platform, config/allocation version, unit type, expected, actual, evidence và status. Chỉ ghi **PASS** khi có actual evidence; chưa chạy là **NOT RUN**; **N/A** cần lý do.

### 16.1. E01–E10 — Assignment và identity stability

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E01** | Cùng account mở app 5 lần trong experiment. | Variant không đổi. |
| **E02** | Cùng installation offline rồi online. | Cached assignment hợp lệ giữ nguyên. |
| **E03** | Account đăng nhập trên thiết bị thứ hai. | Account-level assignment nhất quán. |
| **E04** | Anonymous install được gán A rồi login account đã gán B. | Identity merge theo policy, có audit, không random tùy tiện. |
| **E05** | Reinstall app với account-level experiment. | Assignment fetch lại ổn định. |
| **E06** | Reinstall app với install-level experiment. | New installation handling đúng policy. |
| **E07** | Hai accounts dùng chung một device. | Assignment/cache không rò giữa accounts. |
| **E08** | User logout trong onboarding. | Account state tách đúng, flow không gán nhầm. |
| **E09** | Allocation version tăng khi experiment đang chạy. | Version/policy xác định rõ; không silent re-randomize. |
| **E10** | 50/50 allocation với 10.000 eligible units giả lập. | Bucket mapping deterministic và counts phù hợp expected. |

### 16.2. E11–E20 — Eligibility, config và version compatibility

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E11** | App version thấp hơn minimum supported. | Baseline/not eligible, không render variant mới. |
| **E12** | Android/iOS capability set khác nhau. | Config tương thích theo platform/capability. |
| **E13** | Config schema version không hỗ trợ. | Safe fallback và diagnostic event. |
| **E14** | Config fetch timeout. | App vẫn usable; cached safe snapshot hoặc baseline. |
| **E15** | Config payload thiếu required field. | Validation fail closed; không exposure variant. |
| **E16** | Config có unknown optional field. | Client cũ xử lý theo compatibility rule. |
| **E17** | Config hết TTL khi offline. | Stale policy/baseline được áp dụng, không random mới. |
| **E18** | Config đổi giữa onboarding flow. | Flow đang chạy giữ snapshot, trừ emergency stop. |
| **E19** | Kill switch bật khi app online. | Ngừng exposure mới, fallback an toàn. |
| **E20** | Kill switch bật khi app offline dùng cached config. | TTL/fallback policy có hiệu lực; không hứa nhận ngay. |

### 16.3. E21–E30 — Exposure và event quality

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E21** | Assignment có nhưng user không mở screen. | Có assignment, không exposure. |
| **E22** | Paywall view render nhiều lần do recomposition. | Exposure dedupe theo policy. |
| **E23** | User thật sự thấy paywall B. | Exposure ghi đúng B/config/build. |
| **E24** | Screen prefetch nhưng chưa visible. | Không ghi exposure. |
| **E25** | App offline lúc exposure. | Event lưu bền, occurred_at/event ID giữ nguyên. |
| **E26** | Event upload retry 3 lần. | Deduplicate theo event ID. |
| **E27** | Event schema version cũ gửi lên ingestion. | Compatibility/quarantine theo contract. |
| **E28** | Consent analytics bị từ chối. | Không gửi analytics trái policy. |
| **E29** | User rút consent giữa experiment. | Collection dừng/xử lý data theo policy. |
| **E30** | Event time khác ingestion time do offline. | Attribution dùng event time/authoritative source đúng định nghĩa. |

### 16.4. E31–E40 — Lifecycle và app release

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E31** | Android Activity recreation giữa onboarding. | Snapshot/progress được restore đúng. |
| **E32** | Android process death giữa paywall. | Assignment và pending transaction state không mất. |
| **E33** | iOS app background khi Store sheet mở. | Transaction reconcile khi quay lại. |
| **E34** | iPad scene recreation. | Scene state restore, không trộn account. |
| **E35** | App update giữa experiment. | Assignment/history giữ nguyên; config theo capability. |
| **E36** | Android staged rollout chưa tới app cũ. | App cũ không nhận variant unsupported. |
| **E37** | iOS release chậm hơn Android. | Platform/version cohort phân tích riêng. |
| **E38** | App force quit rồi mở lại. | Không tạo assignment/exposure duplicate ngoài policy. |
| **E39** | Clock thiết bị sai 2 ngày. | Start/end/expiry authoritative theo server UTC. |
| **E40** | Offline onboarding progress sync sau 24 giờ. | Event time và flow snapshot được giữ, không đổi variant. |

### 16.5. E41–E50 — Paywall, billing và entitlement

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E41** | Product metadata tải thành công. | Giá/period/terms đúng locale/store. |
| **E42** | Product ID trong config không tồn tại. | Không hiển thị CTA mua sai; billing guardrail alert. |
| **E43** | User tap CTA nhưng cancel store sheet. | Purchase initiated/cancelled, không purchase success. |
| **E44** | Store trả pending transaction. | Pending state, không grant entitlement giả. |
| **E45** | Transaction verified và backend grants entitlement. | Purchase confirmed một lần. |
| **E46** | Store callback được gửi lặp. | Backend idempotent, không duplicate entitlement/revenue. |
| **E47** | Restore purchases sau experiment stop. | Restore vẫn hoạt động, không tính new purchase sai. |
| **E48** | Backend verification tạm unavailable. | Pending/reconcile, không grant sai. |
| **E49** | Renewal transaction đến sau khi paywall đóng. | Link đúng account/transaction lineage. |
| **E50** | User đổi account trong lúc purchase pending. | Transaction không gán vào account sai; policy rõ. |

### 16.6. E51–E60 — Refund, cancellation và cohort maturity

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E51** | Refund notification được gửi lặp. | Deduplicate, canonical transaction state đúng. |
| **E52** | Refund event đến trễ 20 ngày. | Cohort update đúng; giữ maturity metadata. |
| **E53** | User cancel auto-renew nhưng entitlement còn hạn. | Cancellation khác refund/expiration. |
| **E54** | Partial refund. | Amount/count metric xử lý theo definition. |
| **E55** | Refund một renewal trong subscription lineage. | Gắn đúng transaction/original transaction. |
| **E56** | Refund cohort chưa đủ follow-up window. | Mark immature, không coi rate = 0. |
| **E57** | Store notification out of order. | Backend reconcile canonical state. |
| **E58** | Chargeback/dispute event. | Phân loại riêng, không gộp refund tùy tiện. |
| **E59** | Variant B tăng conversion nhưng refund vượt threshold. | Safety gate chặn ship/trigger investigation. |
| **E60** | Variant A/B có khác số support complaints. | Phân tích cohort/taxonomy, không dùng raw ticket count mù. |

### 16.7. E61–E70 — Crash, ANR và performance guardrails

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E61** | Crash-free sessions giảm ở B trên Android build mới. | Guardrail phân rã đúng variant/build. |
| **E62** | Android ANR tăng trong onboarding B. | ANR guardrail alert và runbook kích hoạt. |
| **E63** | iOS watchdog termination tăng. | iOS stability guardrail độc lập, không gọi ANR. |
| **E64** | Crash report thiếu R8 mapping/dSYM. | Symbolication quality alert; không kết luận root cause. |
| **E65** | Paywall B làm startup chậm. | Startup/screen latency guardrail phát hiện. |
| **E66** | Product lookup gây main-thread blocking. | Performance test phát hiện; UI không block. |
| **E67** | Billing error rate tăng vì product unavailable. | Billing guardrail stop/rollback. |
| **E68** | Draft mất sau process death trong variant onboarding. | Data integrity safety stop. |
| **E69** | Analytics SDK crash làm app startup fail. | Core app fallback/SDK isolation theo design. |
| **E70** | Crash volume tăng do traffic tăng nhưng rate không đổi. | Dashboard dùng denominator, không alert theo raw count đơn thuần. |

### 16.8. E71–E80 — Statistics, rollout và governance

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **E71** | Observed assignment ratio lệch mạnh 50/50. | SRM alert; hold efficacy conclusion. |
| **E72** | Analyst peek mỗi ngày và muốn dừng khi p-value thấp. | Stopping rule đã đăng ký được áp dụng. |
| **E73** | Trial cohort chưa mature. | Paid conversion chưa được kết luận. |
| **E74** | Refund window chưa hết. | Cohort marked immature. |
| **E75** | Android tăng, iOS giảm. | Platform heterogeneity được báo riêng. |
| **E76** | 30 subgroup cuts, một subgroup thắng. | Exploratory label/multiple-comparison caution. |
| **E77** | Primary metric tốt, crash guardrail fail. | Không ship theo efficacy đơn lẻ. |
| **E78** | Emergency kill switch do security/data loss. | Dừng ngay theo incident policy, không chờ significance. |
| **E79** | Experiment đóng nhưng transaction/refund còn pending. | Enrollment dừng, reconciliation/follow-up tiếp tục. |
| **E80** | Test plan có expected nhưng chưa có actual device evidence. | Status NOT RUN, không báo PASS. |

### 16.9. Mẫu actual record cho E33

~~~text
Case: E33
Platform / app build / iOS version / device:
Experiment / variant / config snapshot:
Purchase attempt ID / store transaction reference:
Precondition: store sheet open, app enters background
Action: return to app after store callback
Expected: reconcile transaction and entitlement from authoritative source
Actual:
Receipt/verification evidence:
Status: PASS / FAIL / NOT RUN
Defect owner / retest:
~~~

### 16.10. Điều kiện nghiệm thu ma trận

E01–E20 cần assignment/config evidence; E21–E30 cần event/exposure lineage; E31–E40 cần lifecycle/build evidence; E41–E60 cần store/backend transaction records; E61–E70 cần crash/ANR/performance denominators; E71–E80 cần analysis protocol và decision logs. Screenshot không chứng minh stable assignment, purchase verification hay refund maturity.

## 17. Bài thực hành FieldNotes A–M

### 17.1. Fixture và quy tắc làm bài

FieldNotes dùng một ứng dụng mobile giả lập có onboarding, paywall subscription, Android/iOS clients, assignment service, remote config, analytics ingestion và backend entitlement. Mỗi phần A–M là bài toán độc lập; reset assignment, event, transaction, cohort và app build giữa các phần. Dữ liệu không phải production data. Người học cần chỉ ra assumptions, expected state, evidence và quyết định.

### 17.2. Phần A — Stable assignment qua thiết bị

User `U-101` mở Android lần đầu và được gán A theo installation ID. Sau đó user login account `A-77` đã có assignment B trên iPhone. Hai app cùng hiển thị paywall trong một tuần. Đề xuất randomization unit và identity merge policy. Nêu cách xử lý exposure history đã ghi ở hai thiết bị để không tự đổi nhóm theo mỗi launch.

### 17.3. Phần B — Kiểm tra SRM

Một experiment dự kiến allocation 50/50 có 10.000 eligible assignments: A = 6.100, B = 3.900. Exposure events là A = 4.200, B = 3.700. Hãy xác định SRM nằm ở assignment hay exposure; nêu những nguyên nhân cần kiểm tra trước khi phân tích conversion. Không dùng exposure counts để thay assignment ratio.

### 17.4. Phần C — Assignment không phải exposure

Một user được gán B, nhưng không mở paywall. App prefetch config, render paywall off-screen rồi user force quit. Sau hai ngày user mở app, paywall B visible. Hãy quyết định thời điểm ghi exposure, event time, dedup key và cách xử lý offline upload.

### 17.5. Phần D — Config và app version

Variant B cần field `layout_schema=3`; Android build 5.3 chỉ hiểu schema 2, iOS build 5.4 hiểu schema 3. Remote config được rollout tới cả hai builds. Đề xuất eligibility/capability/fallback và event metadata; giải thích vì sao không được ghi exposure B khi Android silently bỏ qua field.

### 17.6. Phần E — Offline và process death

User được gán A, bắt đầu onboarding, đi offline ở bước 2 và app bị OS kill. Trong thời gian đó allocation config được version 5 cập nhật. Khi app mở lại sau 12 giờ, hãy xác định variant/snapshot nào được dùng, event nào được upload và trường hợp nào kill switch được áp ngay.

### 17.7. Phần F — Purchase timeout sau commit

User thấy paywall B và bắt đầu purchase. Store xác nhận transaction; backend grant entitlement nhưng app không nhận response do network timeout. User mở lại app và bấm mua lần nữa. Đề xuất state machine, IDs, reconcile flow và event dedup để không grant hoặc tính revenue hai lần.

### 17.8. Phần G — Refund maturity

Hai variant có 1.000 verified purchases mỗi nhóm. Sau 3 ngày, A có 4 refunds, B có 8 refunds. Refund follow-up window là 30 ngày; cohort B có 2 refund events bị gửi lặp. Tính tỷ lệ quan sát thô sau dedupe và nêu vì sao chưa thể kết luận B có refund rate cuối cùng gấp đôi A.

### 17.9. Phần H — Crash guardrail

Baseline crash-affected session rate là 0.20%. Variant B có 0.35% trên Android build 5.5; iOS không đổi. Guardrail đã đăng ký cho phép tăng tối đa 0.05 percentage point. Xác định threshold breach, hành động an toàn và evidence cần thu trước khi quy lỗi cho nội dung paywall.

### 17.10. Phần I — Conversion tăng nhưng billing errors tăng

Variant B tăng paywall CTA taps 12% tương đối, verified purchases tăng 2% tương đối nhưng billing initiation errors tăng từ 1% lên 4%. Đề xuất cách đọc kết quả, phân tích funnel và quyết định ship/hold. Không coi CTA taps là purchase outcome.

### 17.11. Phần J — Platform release skew

Android build 5.5 hỗ trợ variant B và đã rollout 70%; iOS build 5.4 chỉ hỗ trợ A và mới rollout 20%. Traffic, acquisition mix và app version distribution khác nhau. Hãy đề xuất báo cáo platform/build và population definition để tránh pooled result gây hiểu lầm.

### 17.12. Phần K — Kill switch và transaction đang pending

Paywall B có sai product metadata trên một market. Nhóm bật kill switch khi 120 users đang ở paywall, 7 purchase flows pending và 3 users đã có verified transaction. Xác định điều gì phải dừng ngay, điều gì phải tiếp tục reconcile và cách bảo toàn entitlement/assignment history.

### 17.13. Phần L — Statistical interpretation

Primary metric là onboarding completion. A = 40.0%, B = 40.6%, absolute difference +0.6 percentage point, 95% confidence interval [-0.2, +1.4] pp. MDE là +1.0 pp. Hãy giải thích kết quả có đủ bằng chứng ship không, và phân biệt inconclusive với no effect.

### 17.14. Phần M — Viết experiment brief

Thiết kế một onboarding experiment thử giảm từ 5 bước xuống 3 bước cho user mới. Ghi hypothesis, eligibility, randomization unit, variants, exposure, primary metric, crash/ANR/refund guardrails (nếu liên quan), app version support, config version, sample size/stopping rule, kill switch và analysis owner. Giải thích tại sao refund guardrail có thể không phải metric trực tiếp cho onboarding-only experiment nhưng vẫn cần theo dõi nếu onboarding dẫn user tới paywall.

## 18. Đáp án tự đối chiếu FieldNotes A–M

### 18.1. Đáp án A — Identity conflict

Nếu mục tiêu là user/account-level experiment, account `A-77` assignment B là authority sau login. Tuy nhiên exposure A đã xảy ra trên installation trước login; không thể xóa lịch sử hoặc giả user chưa từng thấy A. Policy nên được định trước: giữ installation assignment cho cohort anonymous tới hết experiment, hoặc khi login phát hiện collision thì đánh dấu identity conflict và loại khỏi primary analysis theo rule đã đăng ký; không silently đổi B/A. Nếu account-level assignment được ưu tiên, ghi merge event, collision và contamination; exposure mới theo B chỉ khi policy cho phép. Với paywall/subscription, account-level thường phù hợp hơn để giữ experience ổn định giữa thiết bị, nhưng anonymous-to-account merge cần xử lý rõ.

### 18.2. Đáp án B — SRM

Assignment ratio là A 6.100/10.000 = 61%, B 39%, lệch rõ so với 50/50; SRM nằm ngay ở assignment. Exposure counts A 4.200, B 3.700 cũng không cân bằng, nhưng không dùng chúng thay assignment. Kiểm bucketing/hash/salt, unit normalization, eligibility filters, duplicate unit IDs, platform/build support, account merge, assignment service caching và event loss. Hold efficacy analysis cho tới khi giải thích mismatch; kiểm theo platform/version/time để khoanh vùng.

### 18.3. Đáp án C — Exposure

Prefetch và off-screen render không đủ điều kiện exposure. Ghi exposure khi paywall B thực sự visible theo exposure rule (ví dụ screen visible với product details hợp lệ). Event time là thời điểm đó, event ID tạo một lần; dedup key theo experiment + unit + variant + surface + policy window. Nếu offline, persist event và upload sau với occurred_at/event ID gốc. Force quit trước khi visible không tạo exposure.

### 18.4. Đáp án D — Compatibility

Android 5.3 không hiểu schema 3 nên không eligible cho B; server phải cấp baseline A hoặc exclude trước assignment/exposure. iOS 5.4 có thể nhận B sau validation. Ghi app version/build, platform, schema/config/allocation version và capability. Không ghi B exposure khi UI thực tế hiển thị fallback/partial fields; nếu config unsupported, log config_rejected hoặc fallback event riêng.

### 18.5. Đáp án E — Offline lifecycle

Nếu A đã được assign và flow snapshot được persist, khi resume tiếp tục A theo snapshot cũ dù allocation config version 5 mới được phát hành. Events offline (assignment/exposure/step completion) giữ event time/event ID/config snapshot và upload sau. Kill switch safety có thể override ở boundary an toàn nếu treatment có lỗi nghiêm trọng; ghi reason, fallback version và state transition. Không đổi variant chỉ vì config mới hoặc reconnect.

### 18.6. Đáp án F — Purchase reconcile

Purchase attempt ID gắn flow; store transaction ID định danh transaction; operation/idempotency key cho backend verification/grant; request ID riêng cho mỗi network attempt. Sau timeout, state là Unknown/Pending reconcile chứ không phải Failed. Khi app mở lại, query transaction updates/receipt/backend entitlement, verify transaction và chỉ grant một lần. CTA mới không nên khởi tạo mutation duplicate khi transaction cũ chưa reconcile; event purchase success/revenue chỉ từ verified transaction, dedupe theo transaction/event IDs.

### 18.7. Đáp án G — Refund maturity

A: 4/1.000 = 0,4%. B có 8 events nhưng 2 events là delivery duplicates, còn 6 unique refunds: 6/1.000 = 0,6%. Đây là tỷ lệ quan sát sau 3 ngày; cửa sổ 30 ngày chưa mature nên refund còn có thể đến muộn. Cần dedupe bằng event/transaction identity, reconcile canonical store state và so cohort cùng maturity. Không kết luận B cuối cùng gấp đôi A.

### 18.8. Đáp án H — Crash guardrail

B tăng 0,35% - 0,20% = +0,15 percentage point, vượt ngưỡng +0,05 pp. Đây là guardrail breach; dừng rollout/exposure B trên Android build 5.5 theo protocol, cân nhắc kill switch/rollback. Thu crash reports đã symbolicate đúng build, OS/device, variant/config snapshot, breadcrumbs, screen, release changes và denominator completeness. Chưa thể kết luận nội dung paywall là root cause; có thể là build/plugin/regression khác trùng cohort.

### 18.9. Đáp án I — Billing errors

CTA taps là leading indicator, không phải paid conversion. Verified purchases chỉ tăng 2% relative trong khi billing initiation errors tăng từ 1% lên 4% (tăng 3 pp, gấp 4 lần). Hold ship, phân tích product availability, store response codes, offer/product IDs, platform/build, pending/failed/verified funnel và crash/ANR. Kiểm terms/price display và support. Chỉ cân nhắc rollout khi billing guardrail đạt và verified purchase outcome/uncertainty được hiểu.

### 18.10. Đáp án J — Version skew

Báo eligible population riêng theo platform/build/capability; Android 5.5 treatment cohort và iOS 5.4 baseline-only không thể xem là cùng treatment exposure. Estimate trong platform/version cohort có cả A/B eligible; ghi rollout coverage và acquisition mix. Nếu cần pooled estimate, dùng stratification/weighting đã định trước và báo interaction/heterogeneity; không gộp raw rates để che platform effect.

### 18.11. Đáp án K — Kill switch

Dừng ngay exposure mới và purchase initiation mới của paywall B ở market sai product metadata; fallback tới paywall baseline có product metadata đúng. 7 purchase flows pending phải tiếp tục reconcile với store/backend, không xóa/cancel mù. 3 verified transactions giữ entitlement theo canonical transaction state. Giữ assignment/exposure/audit history; thông báo Support, kiểm refund/chargeback/terms impact và theo incident policy. Không sửa lịch sử variant.

### 18.12. Đáp án L — Inconclusive

Difference +0,6 pp nhưng 95% interval [-0,2, +1,4] pp bao gồm 0 và cả effect lớn hơn MDE +1 pp. Kết quả chưa chứng minh B có lợi cũng chưa chứng minh không có effect thực tế; uncertainty còn rộng. Cần tuân sample/stopping protocol, có thể tiếp tục nếu protocol cho phép và guardrails đạt, hoặc kết luận inconclusive. Không ship chỉ vì point estimate dương.

### 18.13. Đáp án M — Brief

Ví dụ brief:

~~~text
Experiment: onboarding_3_step_v1
Question: Does a shorter onboarding improve completion?
Hypothesis: 3 steps increase 24h completion without stability harm.
Population: new users on supported Android/iOS builds.
Unit: account when authenticated; install-level pre-login with
      explicit collision/merge policy.
Variants: A = existing 5-step flow; B = 3-step flow.
Exposure: first eligible flow screen visible.
Primary: 24h completion / eligible assigned users (ITT).
Guardrails: crash-free sessions, Android ANR, iOS hangs,
            startup/screen latency, permission denial, data loss.
Paywall follow-up: verified purchase, billing errors, refunds
                   and early cancellation for downstream cohort.
Config: schema v2, allocation v1, config snapshot immutable per flow.
Versions: only builds that support both variants.
Stopping: sample size/MDE/power and fixed horizon pre-registered.
Kill switch: data loss, severe crash, privacy/permission violation.
Owner: Product + Data; Mobile/QA/Billing review.
~~~

Refund không phải primary metric trực tiếp nếu treatment chỉ thay onboarding, nhưng nếu onboarding thay đổi paywall exposure/traffic hoặc user journey tới purchase, cần theo dõi downstream purchase/refund cohort và báo maturity. Không ép refund làm metric primary khi volume/window không phù hợp.

### 18.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Randomization | Unit và identity merge policy rõ, assignment sticky |
| Exposure | Chỉ ghi khi treatment thực sự visible |
| Versioning | Config/schema/build compatibility có fallback |
| Billing | Verified transaction/entitlement là nguồn authoritative |
| Refund | Dedup, cohort window và maturity rõ |
| Stability | Crash/ANR/hang guardrails có denominator/threshold |
| Statistics | Primary metric, MDE, power và stopping rule pre-registered |
| Decision | Ship/hold/rollback dựa primary + guardrails + data quality |

Không đạt nếu random lại mỗi session, coi CTA tap là purchase, coi chưa refund là refund rate bằng 0 hoặc ship variant có guardrail breach.

## 19. Runbooks vận hành experiment

### 19.1. Runbook A — SRM hoặc assignment ratio lệch

~~~text
1. Freeze efficacy interpretation; preserve current assignment ledger.
2. Confirm eligible population and allocation version.
3. Compare assigned units by platform/build/country/time.
4. Inspect hash/salt/unit normalization and duplicate identities.
5. Check eligibility drift, rollout gates and app-version support.
6. Compare assignment event delivery and ingestion completeness.
7. Identify root cause; repair only through audited versioned changes.
8. Restart/redefine experiment if randomization validity was compromised.
~~~

Không đổi allocation âm thầm để làm chart trở lại 50/50; assignment history cần được bảo toàn.

### 19.2. Runbook B — Exposure thấp hơn assignment

Kiểm user chưa mở app, screen render failure, config unsupported, permission/consent gate, flow abandoned và offline event delay. So app version/config snapshot và exposure visibility rule. Không tự tạo exposure từ assignment để lấp gap; báo assignment-to-exposure funnel riêng.

### 19.3. Runbook C — Config lỗi hoặc variant không render

Lấy schema/config/allocation versions, app build/capability, validation error và cached snapshot. Kiểm payload required fields, product IDs, variant mapping và signature/expiry. Ngừng exposure variant lỗi, fallback safe baseline, giữ flow snapshot đang chạy theo safety policy và tạo config version mới có audit.

### 19.4. Runbook D — App cũ nhận config mới

Xác minh minimum app version/capability gate và server cache key. Reproduce bằng binary cũ thật, không chỉ simulator mới. Loại app cũ khỏi eligibility hoặc phục vụ baseline; không ghi exposure nếu UI không thực sự dùng treatment. Thêm compatibility contract test cho version range.

### 19.5. Runbook E — Assignment đổi sau reinstall/login

Kiểm randomization unit, identity merge, install/account mapping và storage persistence. So assignment ledger trước/sau; xác định exposure contamination. Áp policy đã đăng ký (account priority, install stickiness hoặc exclusion), audit correction và không tự random lại theo launch.

### 19.6. Runbook F — Event duplicate hoặc missing

So event IDs, event time, ingestion time, queue retries, schema rejects, consent và app process death. Với duplicate, kiểm dedupe idempotency; với missing, kiểm queue/TTL/upload failures. Không dùng raw ingestion count để tính conversion trước reconciliation.

### 19.7. Runbook G — Purchase callback nhưng entitlement sai

Thu purchase attempt ID, store transaction/original transaction IDs, verification result, backend receipt và account mapping. Reconcile canonical store state; kiểm idempotency/duplicate callbacks và pending state. Không grant dựa vào client event hoặc xóa transaction khi experiment dừng.

### 19.8. Runbook H — Refund rate spike

Kiểm cohort maturity, transaction denominator, partial refunds, duplicate notifications, original transaction lineage và store/server reconciliation. Phân tách refund, cancellation, expiration và chargeback. Nếu threshold breach đáng tin, hold/rollback variant theo protocol; giữ user management/restore flows.

### 19.9. Runbook I — Crash/ANR guardrail breach

~~~text
1. Confirm denominator, event coverage and variant/build attribution.
2. Freeze rollout or activate scoped kill switch per threshold.
3. Capture exact binary, symbols/mappings and config snapshot.
4. Break down by platform, OS, device, build and screen.
5. Inspect crash/ANR/hang stacks, breadcrumbs and recent changes.
6. Verify whether treatment is causal or shares a release confounder.
7. Patch/fallback, run regression and canary before resuming.
8. Keep monitoring after exposure stops for installed clients.
~~~

Emergency crash/data-loss/security stop không cần chờ significance. Causal attribution vẫn cần evidence sau khi đã bảo vệ user.

### 19.10. Runbook J — Billing errors tăng

Kiểm store availability, product/offer IDs, localized product metadata, billing library/StoreKit path, account eligibility, purchase response codes và verification. So CTA → initiation → pending → verified funnel theo platform/build. Dừng variant nếu sai terms/product mapping hoặc vượt threshold; không chỉ tối ưu CTA taps.

### 19.11. Runbook K — Refund cohort chưa mature

Gắn maturity label theo purchase cohort và observation window. Chờ follow-up theo protocol, tiếp tục ingest store/server updates và reconcile duplicates. Báo interim result rõ là immature; không dùng zero refund như final outcome. Nếu có safety/legal concern, xử lý riêng không phụ thuộc maturity.

### 19.12. Runbook L — Kill switch

Xác định experiment/variant/market/platform/build scope, owner và reason. Ngừng exposure mới, phục vụ fallback đã test; bảo toàn assignment/exposure history. Purchase pending tiếp tục reconcile; verified entitlement không bị xóa. Kiểm app offline/cached config và TTL; ghi audit/alert và thông báo Support.

### 19.13. Runbook M — Pooled result che platform regression

Tách Android/iOS, build/OS cohort và eligible population. Kiểm treatment availability, sample size, release skew, acquisition mix và interaction. Báo platform effects với interval; nếu một platform breach guardrail, không để pooled uplift hợp thức hóa rollout toàn bộ.

### 19.14. Runbook N — Experiment đã dừng nhưng outcome còn đến

Ngừng enrollment/exposure mới; tiếp tục transaction/refund/retention reconciliation theo attribution window. Giữ config/assignment snapshot và audit. Chốt analysis sau khi cohort mature hoặc đánh dấu censored/incomplete. Không xóa experiment ID khiến events muộn không thể gắn cohort.

### 19.15. Runbook O — Privacy/consent issue

Ngừng collection/treatment liên quan ngay theo policy, giới hạn access tới data, preserve audit cần thiết và thông báo Privacy/Legal/Security owners. Xác định events/units bị ảnh hưởng, retention/deletion obligation và app versions. Không gửi thêm raw identifiers để “debug” consent defect.

### 19.16. Runbook P — Đóng experiment và handoff

~~~text
Experiment ID / owner:
Final allocation/config/schema versions:
Enrollment and exposure cutoff:
Population / randomization unit:
Primary metric / estimate / interval:
Guardrails by platform/build:
SRM / event quality / reconciliation:
Purchase/refund cohort maturity:
Decision: ship / hold / rollback / inconclusive:
Rollout percentage / kill switch state:
Known limitations and follow-up owner:
Analysis snapshot / audit references:
~~~

Đóng experiment chỉ khi decision, cohort maturity và follow-up được ghi rõ. Nếu refund/retention chưa đủ thời gian, giữ trạng thái pending cho các metric đó.

## 20. Checklist nghiệm thu onboarding/paywall experiment

### 20.1. Experiment design

- [ ] Hypothesis có thể bác bỏ và có rationale.
- [ ] Population/eligibility định nghĩa trước randomization.
- [ ] Randomization unit phù hợp identity/business model.
- [ ] Assignment sticky và deterministic hoặc server-authoritative.
- [ ] Identity merge/reinstall/device change có policy.
- [ ] Variants immutable và không đổi treatment giữa flow.
- [ ] Exclusion groups/overlapping experiments được kiểm.
- [ ] Primary/secondary/guardrails được đăng ký trước.

### 20.2. Assignment và exposure

- [ ] Assignment event khác exposure event.
- [ ] Exposure chỉ ghi khi treatment thực sự visible.
- [ ] Event ID ổn định qua retry; dedup policy rõ.
- [ ] Offline event queue bounded và giữ event time.
- [ ] Consent/privacy rules được tuân thủ.
- [ ] SRM dashboard theo platform/build/unit có alert.
- [ ] Assignment/exposure history có audit.

### 20.3. Config và app version

- [ ] Config/schema/allocation versions tách biệt app version.
- [ ] Supported app version/capability gates rõ.
- [ ] Atomic snapshot, validation và TTL hoạt động.
- [ ] App cũ nhận baseline hoặc not eligible.
- [ ] Offline fallback không random lại.
- [ ] Flow snapshot không đổi giữa session.
- [ ] Kill switch/rollback đã test cả online/offline.
- [ ] Config changes có audit/reviewer.

### 20.4. Onboarding và paywall UX

- [ ] Onboarding không làm mất progress/draft khi lifecycle interrupt.
- [ ] Permission chỉ xin khi cần và có fallback.
- [ ] Paywall hiển thị localized price/period/trial/renewal terms chính xác.
- [ ] Restore/manage subscription vẫn truy cập được.
- [ ] Cancel/pending/error states rõ và không ép user mua.
- [ ] Accessibility, Dynamic Type, localization và platform conventions được kiểm.
- [ ] CTA tap không bị tính thành purchase.

### 20.5. Billing và refund

- [ ] Store transaction được verify theo backend policy.
- [ ] Entitlement là server/store-authoritative.
- [ ] Purchase attempt ID, transaction ID và experiment ID tách riêng.
- [ ] Duplicate callbacks/notifications được dedupe.
- [ ] Pending/restore/renewal/revocation được xử lý.
- [ ] Refund/cancellation/expiration/chargeback phân biệt.
- [ ] Refund denominator, attribution và maturity rõ.
- [ ] Cohort chưa mature được đánh dấu.

### 20.6. Guardrails

- [ ] Crash-free sessions/users có denominator rõ.
- [ ] Android ANR và iOS hang/watchdog báo riêng theo platform.
- [ ] Startup/screen latency/jank/memory được theo dõi.
- [ ] Billing errors và pending transaction stuck có threshold.
- [ ] Data loss/duplicate/entitlement mismatch có safety stop.
- [ ] Privacy/security incidents có emergency stop.
- [ ] Threshold/owner/alert/kill switch đã đăng ký.

### 20.7. Statistics và decision

- [ ] Baseline, MDE, sample size, power và stopping rule được định trước.
- [ ] Không peek/dừng tùy ý để tối ưu p-value.
- [ ] Effect size, confidence interval và sample size được báo.
- [ ] ITT và exposure-based estimands được phân biệt.
- [ ] SRM/data quality pass trước efficacy interpretation.
- [ ] Platform/version heterogeneity được kiểm.
- [ ] Primary metric không bị thay sau hoc.
- [ ] Decision xét primary + guardrails + maturity + cost.

### 20.8. Release/operations

- [ ] Internal/canary config được xác minh.
- [ ] Android staged rollout/iOS release skew được tính.
- [ ] Build/config/experiment snapshots được lưu.
- [ ] Support biết cohort/variant và escalation path.
- [ ] Rollback không xóa assignment/transaction history.
- [ ] Outcome windows tiếp tục được theo dõi sau enrollment cutoff.
- [ ] Analysis snapshot và decision record được lưu.

### 20.9. Mẫu experiment review record

~~~text
Experiment ID / question:
Hypothesis / population / unit:
Assignment authority / allocation version:
Variant definitions / config schema:
Supported app versions / capabilities:
Exposure rule / event schema:
Primary metric / denominator / window:
Guardrails / thresholds / owners:
Sample size / MDE / power / stopping:
Purchase/refund reconciliation:
Privacy/accessibility review:
Kill switch / rollback:
Decision / analysis snapshot / follow-up:
~~~

### 20.10. Mười câu hỏi trước khi mở traffic

1. Một user có thấy cùng variant qua app restart, device change và login không?
2. App cũ có hiểu config hoặc được fallback trước exposure không?
3. Exposure có chứng minh màn hình thực sự visible không?
4. Offline events có giữ event ID/time/config snapshot không?
5. Purchase được xác nhận bằng transaction/entitlement authoritative chưa?
6. Refund/cancellation có denominator và maturity window rõ chưa?
7. Crash/ANR/hang guardrails có ngưỡng và kill switch chưa?
8. Sample size/MDE/stopping rule có được đăng ký trước chưa?
9. Android/iOS version skew có làm thay đổi population không?
10. Khi dừng experiment, pending transaction và entitlement có tiếp tục an toàn không?

## 21. Tài liệu tham khảo, decision tree và kết luận

### 21.1. Android và Google Play

- [Google Play Billing Library](https://developer.android.com/google/play/billing): product details, purchase flow, purchase states và billing integration.
- [Google Play Billing security](https://developer.android.com/google/play/billing/security): xác minh giao dịch và backend purchase processing.
- [Google Play Billing subscriptions](https://developer.android.com/google/play/billing/subscriptions): subscription lifecycle và entitlement handling.
- [Android Vitals](https://developer.android.com/topic/performance/vitals): crash, ANR, startup và quality signals.
- [Google Play staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): phát hành theo phần trăm và theo dõi rollout.
- [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work có thể ảnh hưởng thời điểm upload events.

### 21.2. Apple platforms và App Store

- [StoreKit](https://developer.apple.com/documentation/storekit): product, purchase, transaction và subscription APIs.
- [StoreKit 2](https://developer.apple.com/documentation/storekit/in-app_purchase): purchase/transaction model cho in-app purchases.
- [App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications): subscription lifecycle/refund-related server events.
- [App Store Server API](https://developer.apple.com/documentation/appstoreserverapi): transaction/subscription status reconciliation.
- [App Analytics](https://developer.apple.com/app-store/app-analytics/): App Store product analytics context.
- [Xcode Organizer](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): crash diagnostics cho release builds.

### 21.3. Remote configuration, experimentation và analytics

- [Firebase Remote Config](https://firebase.google.com/docs/remote-config): remote configuration, rollout và client integration.
- [Firebase A/B Testing](https://firebase.google.com/docs/ab-testing): experiment setup, variants và result interpretation.
- [Firebase Analytics](https://firebase.google.com/docs/analytics): event instrumentation và analytics model.
- [Firebase Crashlytics](https://firebase.google.com/docs/crashlytics): crash reporting và release diagnostics.
- [Google Analytics event measurement](https://support.google.com/analytics/answer/9322688): event naming/measurement concepts.

Các dịch vụ SDK là lựa chọn triển khai, không phải yêu cầu bắt buộc. Dù dùng vendor nào, assignment, exposure, purchase verification, refund maturity và crash denominators vẫn phải có định nghĩa độc lập.

### 21.4. Thống kê và thử nghiệm

- [Microsoft ExP — Online Controlled Experiments](https://www.microsoft.com/en-us/research/group/experimentation-platform-exp/): nguyên tắc thiết kế, phân tích và vận hành controlled experiments.
- [Trustworthy Online Controlled Experiments](https://experimentguide.com/): tài liệu tham khảo về experiment design, SRM, metrics và interpretation.
- [OpenTelemetry](https://opentelemetry.io/docs/): nếu cần trace config fetch, event ingestion và backend transaction path.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): chuẩn propagate trace context qua services.

Đọc tài liệu theo SDK/library/OS version thực tế. Product policy, store requirements, APIs và vendor dashboards có thể thay đổi; xác minh tài liệu chính thức trước release. Ví dụ trong bài không thay thế review của Data/Privacy/Legal/Billing owners.

### 21.5. Decision tree trước khi chạy experiment

~~~mermaid
flowchart TD
    A["Có câu hỏi sản phẩm rõ?"] --> B{"Hypothesis và primary metric định nghĩa được?"}
    B -->|No| C["Làm rõ câu hỏi và metric contract"]
    B -->|Yes| D{"Population và randomization unit rõ?"}
    D -->|No| E["Chốt identity / eligibility / merge policy"]
    D -->|Yes| F{"Client versions hỗ trợ treatment?"}
    E --> F
    F -->|No| G["Fallback hoặc loại khỏi eligibility"]
    F -->|Yes| H["Gán sticky assignment"]
    G --> H
    H --> I["Validate config snapshot"]
    I --> J["Render treatment và record exposure"]
    J --> K["Reconcile outcome / billing / refunds"]
    K --> L{"Data quality và guardrails đạt?"}
    L -->|No| M["Hold / stop / investigate"]
    L -->|Yes| N{"Primary effect practical và đủ evidence?"}
    N -->|No| O["Inconclusive hoặc không ship"]
    N -->|Yes| P["Progressive rollout + monitor"]
~~~

### 21.6. Những ngộ nhận thường gặp

~~~text
"50/50 traffic means every eligible user saw both variants equally." -> FALSE
"Assignment event is the same as exposure."                         -> FALSE
"Randomize again when the app restarts."                             -> FALSE
"A config update can change the middle of an onboarding flow."      -> FALSE
"A purchase button tap is a successful purchase."                   -> FALSE
"A cancelled subscription is a refund."                              -> FALSE
"No refund observed after three days means zero refunds."            -> FALSE
"More conversions justify a crash-rate regression."                  -> FALSE
"Android ANR and iOS hang are the same metric."                       -> FALSE
"A non-significant p-value proves the variants are equal."           -> FALSE
"Stopping a paywall experiment can revoke verified entitlements."   -> FALSE
~~~

Những ngộ nhận này dẫn tới contamination, metric sai, purchase attribution lỗi, refund undercount và quyết định ship không an toàn. Luôn phân biệt assignment/exposure/outcome, config/build version, transaction/entitlement và primary/guardrail metrics.

### 21.7. Lộ trình triển khai

1. Viết experiment brief và xác định câu hỏi/hypothesis.
2. Chốt population, randomization unit, stable identity và collision policy.
3. Định nghĩa assignment/exposure/outcome events cùng schema/IDs.
4. Thiết kế config snapshot, schema compatibility, TTL và fallback.
5. Xác minh StoreKit/Play Billing, backend entitlement và refund lifecycle.
6. Đặt crash/ANR/hang, billing, refund và data-integrity guardrails.
7. Tính sample size/MDE/power, đăng ký stopping rule và analysis plan.
8. Chạy internal/canary, kiểm SRM/event quality, sau đó mở traffic có kiểm soát.
9. Phân tích primary metric cùng guardrails và cohort maturity.
10. Ship/hold/rollback theo decision record; tiếp tục theo dõi transaction/refund và installed versions.

### 21.8. Giới hạn của bài học

- Code Dart/Kotlin/Swift/TypeScript snippets và sơ đồ là ví dụ/pseudocode; **chưa được compile hoặc chạy** trên ứng dụng/SDK cụ thể.
- Các số liệu FieldNotes A–M là fixtures giả lập, không phải kết quả thực nghiệm.
- Ma trận **E01–E80** là kế hoạch kiểm thử độc lập, chưa được thực thi trên thiết bị.
- Ngưỡng crash/refund, sample size, MDE và attribution windows phải dựa trên baseline, risk appetite, store policy và protocol của sản phẩm; không dùng số minh họa như chuẩn chung.
- STEP 4 hoàn tất khi Markdown được ghi/readback và YAML status cập nhật; STEP 6 academic/content QA là bước độc lập chưa thực hiện.

### 21.9. Kết luận

**Thử nghiệm onboarding hoặc paywall với phân nhóm ổn định, cấu hình theo phiên bản và guardrail về crash, hoàn tiền** đòi hỏi nhiều hơn việc chia người dùng thành A và B. Assignment phải gắn với một randomization unit phù hợp và giữ ổn định qua session, thiết bị, reinstall, login và app update theo policy đã định. Exposure chỉ được ghi khi treatment thực sự xuất hiện; outcome phải dựa trên event/transaction có nguồn thẩm quyền. Config cần version hóa, validate, cache có TTL, áp dụng nguyên tử và có fallback cho app cũ/offline.

Paywall experiment phải tôn trọng StoreKit/Google Play Billing, product metadata, pending transactions, verification, entitlement và restore. Refund, cancellation, expiration và revocation là những trạng thái khác nhau; refund cần dedup, cohort window và maturity. Onboarding/paywall chỉ được xem là thành công khi primary metric cải thiện trong khi crash-free sessions, Android ANR, iOS hangs, billing errors, data integrity và refund guardrails vẫn đạt. Một variant tăng conversion nhưng làm app crash hoặc tăng refund không phải chiến thắng.

Ma trận **E01–E80**, FieldNotes **A–M**, runbooks và checklist biến những rủi ro mobile-specific thành điều kiện có thể kiểm chứng. Quyết định cuối cùng phải xét chất lượng assignment/event data, effect size và uncertainty, platform/version heterogeneity, guardrail thresholds và cohort maturity. Mục tiêu là học được tác động thật của trải nghiệm mới, bảo vệ giao dịch và dữ liệu của người dùng, rồi chỉ mở rộng treatment khi cả sản phẩm lẫn hệ thống vận hành đều đủ an toàn.
