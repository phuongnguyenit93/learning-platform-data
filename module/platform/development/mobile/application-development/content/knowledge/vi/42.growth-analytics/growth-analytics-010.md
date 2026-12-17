# Đánh giá tác động thử nghiệm bằng chuyển đổi, doanh thu và giữ chân đã đối soát thay vì chỉ dựa vào số attribution báo cáo

## Mục tiêu học tập

Trong chương **Đo tăng trưởng di động** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, đội phát triển không chỉ tạo ứng dụng Android/iOS chạy đúng, dùng SDK native, lưu dữ liệu ngoại tuyến và phát hành thành công. Đội còn phải quyết định thay đổi onboarding, thông báo, paywall, referral hoặc chiến dịch thu hút người dùng có **thực sự tạo giá trị tăng thêm** hay chỉ làm **các báo cáo phân bổ nguồn cài đặt (attribution) trông đẹp hơn**. Những quyết định này ảnh hưởng quyền riêng tư, pin/mạng, doanh thu, lòng tin người dùng và khả năng duy trì sản phẩm.

Bài này tập trung vào **đánh giá tác động thử nghiệm bằng chuyển đổi, doanh thu và giữ chân đã đối soát, thay vì chỉ dựa vào số attribution báo cáo**. Sau khi học, bạn có thể:

1. Phân biệt **attribution**, **analytics event**, **incrementality**, **causal effect** và **business outcome đã đối soát**; hiểu vì sao credited install/purchase không đương nhiên là kết quả tăng thêm.
2. Xây dựng giả thuyết thực nghiệm, nhóm control/treatment, **unit of randomization**, eligibility, exposure, primary metric, guardrails, time horizon và stop rules cho ứng dụng Android/iOS.
3. Định nghĩa và tính đúng **conversion rate**, **reconciled activation**, **D1/D7/D30 retention**, **net revenue**, **revenue per assigned user**, **incremental cost**, **lift tuyệt đối/tương đối** và economic impact.
4. Thiết kế **server-authoritative event ledger** cho các hành động có giá trị, đối soát với client events, backend receipts, StoreKit/App Store Server API, Google Play Billing/Developer API, refunds, revocations và hệ thống tài chính khi áp dụng.
5. Nhận biết event gửi trễ do offline, duplicate retries, session/account changes, missing attribution, consent, privacy threshold, time-zone và cửa sổ cohort chưa đủ trưởng thành.
6. Phân biệt **intention-to-treat (ITT)** với **exposed/per-protocol analyses**, tránh selection bias, sample-ratio mismatch, peeking, p-hacking và multiple comparisons.
7. Đánh giá kết quả theo **platform, app build, OS, distribution channel, country/locale, existing vs new users** mà không tùy tiện chia nhỏ dữ liệu hoặc làm lộ PII.
8. Đọc giới hạn của Apple **AdAttributionKit/SKAdNetwork**, Android **Play Install Referrer**, MMP, Firebase/Google Analytics, dashboard doanh thu và cửa hàng — không cộng chồng các nguồn báo cáo như cùng một loại users hoặc transactions.
9. Kiểm kỹ thuật thiết kế event ở Kotlin/Swift, vận hành pipeline, đồng bộ ngoại tuyến, idempotency, privacy và tính toàn vẹn A/B assignments.
10. Viết **decision memo** Go/No-Go/Rerun/Partial rollout dựa trên effect size, độ bất định, doanh thu sau đối soát, giữ chân, chi phí triển khai và hard guardrails.

**Phạm vi:** Đây là một bài học tiếng Việt tự chứa về đo tác động thực nghiệm mobile, không phải tài liệu “cách tăng quảng cáo bằng mọi giá” hay tư vấn tài chính. Các tên app, số lượt tải, khoản tiền, nhóm users, SDK versions và timestamps trong tình huống được tạo **để luyện phân tích**, không phải dữ liệu khách hàng hoặc báo cáo sản xuất. `SPECIAL_NOTE` của nhiệm vụ rỗng; không có bộ `PRACTICE_CONTEXT` bên ngoài. Các thay đổi chính sách đo lường, API, thuế và thanh toán phải được kiểm theo tài liệu nhà cung cấp tại thời điểm áp dụng.

## 1. Attribution trả lời câu hỏi nào, experiment trả lời câu hỏi nào?

### 1.1. Hai câu hỏi dễ bị trộn

**Attribution:** “Một lượt cài, mở hoặc giao dịch **được ghi công** cho quảng cáo/kênh/campaign nào theo một quy tắc phân bổ?” **Incrementality:** “Nếu người dùng **không nhận treatment**, họ có chuyển đổi/mua/ở lại hay không — và treatment đã **thay đổi kết quả bao nhiêu**?” Hai phép đo có thể đều hữu ích nhưng trả lời **khác câu hỏi**.

### 1.2. Không đồng nhất credit với đóng góp tăng thêm

Ví dụ user đã có ý định tải Field Inspection, tìm thấy app qua referral link trước khi cài. Attribution partner ghi một install cho kênh referral; nhưng nếu không có referral link user vẫn tự tìm app để cài, **incremental installs có thể bằng 0**. Ngược lại, treatment giảm ma sát onboarding có thể làm thêm người lưu thành công phiếu đầu tiên **sau khi đã cài**, dù attribution installs giữa hai nhóm không đổi.

### 1.3. Một bảng định nghĩa

| Khái niệm | Đơn vị | Đo điều gì | Không chứng minh |
| --- | --- | --- | --- |
| Attributed installs | Installs/postbacks được credit | Quy tắc phân bổ kênh | Incremental installs |
| First opens | App instances/events | App được mở | Unique authenticated users |
| Sign-ups | Tài khoản được tạo/xác minh | Hoàn thành đăng ký | Sử dụng thành công |
| Activation | User đạt giá trị nghiệp vụ lần đầu | Lưu phiếu/hoàn tất flow | Doanh thu/retention |
| Retention D7 | Users hoạt động ngày D7 | Dùng lại theo định nghĩa | Dùng đều mỗi ngày |
| Gross purchases | Purchase events/giá trị danh nghĩa | Phát sinh giao dịch | Net realized revenue |
| Net revenue | Giá trị hợp lệ sau điều chỉnh | Doanh thu theo chính sách đối soát | Lợi nhuận ròng |
| Incremental effect | Treatment minus control | Thay đổi do can thiệp, nếu thiết kế hợp lệ | Giá trị tuyệt đối mọi thị trường |

### 1.4. Đơn vị khác nhau có thể tạo số lớn khác nhau

Một người có thể click nhiều quảng cáo, tải lại app, đăng nhập trên hai thiết bị, dùng coupon và tạo nhiều purchase attempts. Một attribution postback không nhất thiết ánh xạ 1:1 sang một user; client event `purchase_clicked` không phải store-authorized purchase; một store transaction bị refund không thể luôn tính là revenue cuối cùng.

### 1.5. Khi nào attribution vẫn hữu ích?

Attribution giúp vận hành quảng cáo: phân phối creative, nhận tín hiệu nguồn installs, phát hiện bất thường campaign, đánh giá mô hình phân bổ và điều chỉnh ngân sách trong giới hạn. Nhưng muốn quyết định **treatment có hiệu quả tăng thêm**, phải đo counterfactual control bằng randomization/thiết kế causal khác có giả định được công bố, đối chiếu các outcomes đáng tin.

### 1.6. Quy tắc đầu tiên

Không viết “kênh A tạo thêm 1.000 khách hàng” khi chỉ có “kênh A được ghi công 1.000 installs” và không có holdout/counterfactual. Trong báo cáo luôn dùng cụm **reported attributed**, **observed verified** hay **estimated incremental**, không đổi tên để tăng cảm giác chắc chắn.

## 2. Case xuyên suốt: thử nghiệm onboarding của Field Inspection

### 2.1. Sản phẩm synthetic

**Field Inspection** là app Android/iOS cho kỹ thuật viên tạo phiếu kiểm tra, chụp ảnh, lưu offline và đồng bộ sau khi có mạng. Mobile dùng Kotlin/Room/WorkManager và Swift/SwiftData hoặc Core Data/BackgroundTasks tùy bản. Backend xác thực users và chấp nhận thao tác bằng idempotency key. Bản experiment so onboarding **Control A** với **Treatment B** có hướng dẫn tạo phiếu đầu tiên và nhắc đồng bộ theo ngữ cảnh, nhưng không ép xin quyền dữ liệu quá mức.

| Trường | Giá trị minh họa |
| --- | --- |
| Experiment ID | `EXP-ONB-42` |
| Cohort | Người dùng mới, eligible tại đăng ký |
| Allocation | 1:1 randomization theo account nội bộ |
| Control A | Onboarding hiện tại |
| Treatment B | Onboarding ngắn + hướng dẫn lưu phiếu offline |
| Time origin | `assigned_at_utc` |
| Primary outcome | Có ≥1 phiếu **được backend chấp nhận hợp lệ** trong 7 ngày |
| Secondary outcome | Net recognized revenue 30 ngày theo account |
| Retention outcome | Có hành động ứng dụng hợp lệ vào ngày D7 |
| Guardrails | Crash/ANR, lost outbox, permission abuse, latency, refund |
| Platform scope | Android + iOS, phân tầng platform |
| Privacy | Pseudonymous account key, no raw GPS/photo |

### 2.2. Số liệu nghiên cứu giả định

Giả sử phân bổ thành công, theo dõi đủ cửa sổ và đã đối soát:

| Outcome | Control A | Treatment B |
| --- | ---: | ---: |
| Users được random vào nhóm | 10.000 | 10.000 |
| Verified activation ≤7 ngày | 2.000 | 2.300 |
| D7 retained users (fully matured) | 3.000 | 3.150 |
| Net revenue 30 ngày sau reversals, VND | 400.000.000 | 430.000.000 |
| Partner-reported attributed installs | 3.500 | 5.100 |
| Chi phí vận hành **tăng thêm** của treatment trên cohort B, VND | 0 | 50.000.000 |

**Các giả định chặt:** 20.000 assignments hợp lệ và không duplicate, cohort đã trưởng thành đủ D7/30d, số revenue là **giá trị đã điều chỉnh refunds/chargebacks theo cùng chính sách**, **chưa trừ** khoản chi phí vận hành tăng thêm ở dòng cuối; thuế/FX/store fees được xử lý nhất quán trong hai nhóm theo định nghĩa doanh thu được duyệt. Không suy số trên thuộc bất kỳ app thực nào.

### 2.3. Tính thử từ bảng

**Conversion/activation:** A = 2.000/10.000 = 20%; B = 2.300/10.000 = 23%; **absolute lift +3 điểm phần trăm**, **relative lift +15%**. **D7 retention:** 30% → 31,5%; **+1,5 điểm phần trăm** tương ứng +5% relative. **Net revenue per assigned user:** A = 40.000 VND; B = 43.000 VND; **+3.000 VND/user**, +7,5% relative. **Attributed installs:** 3.500 → 5.100, tăng 45,71% — **không phải causal lift** vì metric đó là credit của partner.

### 2.4. Giá trị tăng thêm so với chi phí

Trên 10.000 users treatment, nếu **tạm dùng** net revenue/user difference như estimate incremental và treatment có **50 triệu VND incremental cost**: incremental net revenue = (43.000−40.000)×10.000 = **30 triệu VND**. **Incremental contribution before other costs** = 30−50 = **−20 triệu VND**. Đây chưa là quyết định cuối vì độ bất định, time horizon, long-term LTV, chi phí chưa ghi, platform balance và revenue policy còn phải đánh giá. Nhưng **không thể lấy tăng 45,71% attributed installs để kết luận chiến dịch có lãi**.

### 2.5. Dữ liệu offline U7 làm phép đo dễ sai

Một kỹ thuật viên U7 có 1.000 phiếu và 200 thao tác `PENDING_SYNC` trên máy; lúc mất mạng user bấm lưu phiếu mới, client tạo event `draft_saved_local`. **Activation chính** được định nghĩa là server nhận và xác minh thành công phiếu trong 7 ngày; một local save chưa sync **chưa đủ** theo định nghĩa đó. Nếu pipeline không xét offline delay/maturity thì cohort mất mạng có thể bị đánh fail và gây bias, đặc biệt nếu treatment tác động tới thời gian online/sync.

### 2.6. Không cộng các số thuộc các nguồn khác nhau

3.500/5.100 attributed installs là số partner trả, có attribution windows/privacy modeling/reinstalls và đơn vị riêng. Không cộng với 2.000/2.300 verified activations hoặc 10.000 account assignments như ba tập users rời nhau. Tất cả báo cáo phải ghi **source, grain, eligibility và timestamp**.

### 2.7. Câu hỏi quyết định

Experiment có tín hiệu activation tốt hơn, retention tăng ít và revenue sau điều chỉnh tăng 7,5% theo điểm ước lượng, nhưng chi phí tăng lớn và cần CI/uncertainty. Nếu guardrail data loss/security FAIL, **không ship** dù primary metric tăng. Nếu không có hard issue, lựa chọn có thể là **Rerun/Refine treatment hoặc nhắm một cohort kinh tế hợp lý**, không tự động rollout rộng.

## 3. Bức tranh dữ liệu từ thiết bị tới kết quả đã đối soát

### 3.1. Ba lớp dữ liệu

1. **Client analytics:** impressions, clicks, first open, UI flow, offline local save, experiment exposure; dễ bị duplicate/missing/ad blockers/consent.
2. **Backend-authoritative events:** account verified, business operation committed/accepted, permission rules, transaction entitlement; là cơ sở xác minh nhiều hành động.
3. **Financial/store truth:** Play/App Store transaction status, renewal, refunds, voids, fees, taxes, currency và finance ledger theo reporting policy.

Attribution postbacks thường là **lớp tín hiệu nguồn acquisition**, không cùng grain với account ledger hoặc payments.

### 3.2. Data flow

~~~mermaid
flowchart TD
    A["Campaign / ad network"] --> P["Attributed postbacks / MMP"]
    R["Random assignment service"] --> C["Mobile client: Android / iOS"]
    C --> E["Client events, offline queue"]
    C --> B["Authenticated backend operations"]
    E --> W["Analytics event warehouse"]
    B --> L["Immutable business events"]
    S["Google Play / App Store transactions"] --> T["Verified transaction + reversals"]
    T --> F["Revenue reconciliation ledger"]
    L --> J["Experiment evaluation join"]
    F --> J
    R --> J
    W --> Q["QA / exposure diagnostics"]
    P --> Q
    Q --> J
    J --> D["Conversion + retention + net revenue + uncertainty"]
    D --> DEC["Decision / guardrails"]
~~~

Mũi tên từ attribution vào **QA/diagnostics**, không vào công thức tính causal treatment effect mặc định. Trường hợp đo incrementality của campaign quảng cáo dùng riêng random holdout/geo-lift hoặc thiết kế causal hợp lệ.

### 3.3. Nguồn nào authoritative?

| Metric | Nguồn gốc khuyến nghị | Cần kiểm |
| --- | --- | --- |
| Experiment assignment | Server-side randomization ledger | Stable unit, no reassignment |
| Experiment exposure | Client render + config active | Trễ/offline, ITT denominator |
| Verified activation | Server accepted operation ledger | Idempotency, authZ |
| D7 retention | Product-valid activity events | Offline lag, day semantics |
| Purchase state | Store verified transaction + backend | Pending/revoked/refunded |
| Revenue | Reconciled finance/store ledger | FX, taxes/fees/reversals |
| Attribution | Network/Apple/Play/MMP reports | Postback windows, privacy, duplicates |
| Crashes | Android vitals/Crashlytics/MetricKit | Coverage and app version |

**Nguồn authoritative** không có nghĩa một bảng duy nhất luôn đủ: với B2B SaaS thanh toán ngoài store (theo legal/commercial rules), revenue được đối soát qua PSP/finance tương ứng, không tự bắt mọi doanh thu vào Play/App Store Billing.

### 3.4. Chính sách nguồn sự thật phải được version hóa

Nếu tháng trước định nghĩa revenue là gross purchase event và tháng này đổi thành **net after refunds**, đồ thị “doanh thu tăng/giảm” có thể chỉ là measurement policy change. Lưu metric definition version, account cohort và ngày cut-off, dùng cùng cách tính cho control/treatment, không rewrite lịch sử âm thầm.

### 3.5. Mặt trái của dữ liệu “real-time”

Client báo `purchase_clicked` ngay, store có thể trả `PENDING`, server xác minh sau, refund đến vài tuần sau. **Real-time dashboard** thường là *provisional*, còn **reconciled revenue** cần maturation/finality policy. Một thử nghiệm tối ưu "click mua" có thể tăng 40% nhưng làm refunds tăng 60%.

### 3.6. Quy tắc cột bắt buộc

Mọi báo cáo experiment có `experiment_id`, `variant`, `assignment_timestamp`, `unit_type`, `window`, `metric_version`, `source`, `as_of_utc`, `maturation_status`, `known_missingness` và `privacy_scope`. Bỏ các trường này dễ biến báo cáo attribution thành tuyên bố causal thiếu căn cứ.

## 4. Thiết kế thử nghiệm từ vấn đề người dùng chứ không từ dashboard

### 4.1. Viết giả thuyết có thể kiểm sai

“Nếu onboarding B giảm số bước và cho phép ghi phiếu nháp offline ngay, tỷ lệ **verified activation trong 7 ngày từ assignment** của users mới sẽ tăng so với A, mà không làm giảm retention, net revenue hoặc tăng crash/privacy/data-loss.” Đây là một giả thuyết có **treatment, population, primary outcome và guardrails**.

### 4.2. Chọn primary metric trước khi chạy

Một số đội thay primary metric sau khi thấy số liệu: nếu conversion không tăng thì chuyển sang attribution installs, nếu revenue giảm thì chuyển sang clicks. Đây là **cherry-picking/p-hacking**. Pre-register metric chính, thời gian, population, phân tích ITT, cách xử lý missing/refunds và stopping criteria trước exposure.

### 4.3. Control phải tương đương

Randomization theo stable **account ID** tránh một user vừa nhìn A trên iPad vừa nhìn B trên Android (trừ cross-device design có mục tiêu khác). Chia treatment/control 50:50 bằng backend hash/assignment service, không dùng random mới mỗi screen render. Accounts thuộc cùng team có thể ảnh hưởng nhau (interference); nếu vậy cần **cluster randomization theo tổ chức/workspace**.

### 4.4. Eligible trước khi treatment

Nếu eligibility là “user đã mở photo uploader v2” và B khiến thêm users vào flow, chỉ phân tích nhóm đã vào uploader có thể gây **post-treatment selection bias**. Định nghĩa population từ tín hiệu **trước treatment**: new verified account, region supported, app build capable và consent hợp lệ. Không loại failed sessions vì chúng chưa đạt success.

### 4.5. Exposure khác assignment

Assignment được lưu dù user chưa nhận config hoặc chưa mở màn onboarding; ITT đo tất cả **eligible randomized users**. Exposure metric ghi app thật đã render treatment hay chưa để chẩn đoán delivery. **Per-protocol/on-exposed** có thể hữu ích phụ, nhưng chọn người đã exposed sau randomization có thể phá comparability.

### 4.6. Bộ guardrail đầy đủ

| Loại | Chỉ số/điều kiện |
| --- | --- |
| Ổn định | Crash-free, ANR/hang, startup time |
| Đúng nghiệp vụ | 1.000 rows/200 pending preserved; no duplicate sync |
| Quyền riêng tư | No unauthorized location/camera/tracking |
| Bảo mật | No cross-account U7→U8 leak |
| Người dùng | D7/D30 retention, uninstall/support complaints |
| Kinh tế | Net revenue/refunds/cost per user, not only attributed ROAS |
| Hệ thống | API latency, retries, cache/SDK errors |

**Data loss/security guardrails là hard gates**, không yêu cầu sample size đủ để xác nhận một rò rỉ đã phát hiện.

### 4.7. Pre-registration record

~~~yaml
# Synthetic planning document, not Firebase config.
experiment_id: "EXP-ONB-42"
unit: "authenticated_account"
eligibility: "new_verified_account_before_onboarding"
allocation: {control: 0.5, treatment: 0.5}
primary_metric: "verified_activation_within_7d"
secondary_metrics:
  - "net_revenue_30d_per_assigned_user"
  - "d7_product_retention"
guardrails:
  - "no_outbox_loss"
  - "no_account_leak"
  - "crash_and_sync_latency_limits"
analysis: "intent_to_treat"
window_origin: "assigned_at_utc"
late_data_cutoff: "pre_registered"
stopping_rule: "fixed_horizon_or_valid_sequential_method"
owner: "Product + Experimentation + Mobile + Data"
status: "DRAFT_NOT_LAUNCHED"
~~~

### 4.8. Firebase A/B Testing là công cụ, không là bảo đảm causal

Firebase A/B Testing có thể dùng Remote Config/FCM và cung cấp metrics/p-values/uncertainty theo điều kiện, nhưng cách targeting, assignment, exposure và analytic event definitions vẫn do team phải review. Provider tự chọn leader cho primary goal không thay xem secondary outcomes, business cost hoặc hard safety gates.

## 5. Randomization, eligibility và các cấp đơn vị người dùng

### 5.1. Đơn vị thử nghiệm phải cùng với đơn vị quyết định

Một người dùng có thể sở hữu hai thiết bị, một email làm hai accounts hoặc nhiều nhân viên thuộc cùng doanh nghiệp. Nếu treatment áp vào workspace chung, random theo device làm users cùng team nhiễm hai variants. Chọn random theo **account, workspace hoặc organization** phù hợp product intervention.

### 5.2. Stable assignment

Server lưu `experiment_id + assignment_unit_id + variant + assigned_at_utc`; một account không được tự đổi A→B khi app reinstall hoặc OS đổi. Khi không thể nhận diện trước đăng nhập, sử dụng anonymous assignment có thiết kế merge cụ thể sau login và phân tích sensitivity; **không merge hai variant assignments tùy tiện**.

### 5.3. Sample-ratio mismatch (SRM)

Experiment pre-register 50:50, nhưng data có 9.000 control và 11.000 treatment. Sai lệch có thể do hashing, eligibility, logging, SDK consent, bot, platform startup crash hoặc filter phân tích sai. Kiểm chi-square/SRM diagnostic và data pipeline **trước khi kết luận lift**. SRM không tự xác nhận bias nhưng là cảnh báo chất lượng thí nghiệm.

### 5.4. Stratified randomization

Nếu Android/iOS hoặc region/plan khác biệt rõ, có thể phân tầng **trước assignment** để giữ balance; trong báo cáo cung cấp overall ITT và strata đã pre-register. Không chọn strata sau khi thấy treatment có lợi một nhóm nhỏ rồi chỉ báo nhóm đó.

### 5.5. Holdout cho chiến dịch tăng trưởng

Để đo incremental installs/doanh thu từ **paid ads**, cần một nhóm **không nhận quảng cáo có kiểm soát** theo customer/geo/time clusters hoặc phương pháp tương đương, chú ý interference/spillovers và ad delivery. Attribution partner vẫn dùng để đo credit, nhưng holdout/causal design mới ước lượng **bao nhiêu kết quả sẽ không xảy ra nếu không quảng cáo**.

### 5.6. Network effects và interference

User trong cùng đội Field Inspection có thể thấy phiếu nhau. Nếu một người dùng treatment mời đồng đội thì control có thể hưởng lợi gián tiếp; SUTVA/no-interference bị vi phạm. Giải pháp: cluster randomization theo team khi khả thi, kiểm cross-cluster contamination và dùng uncertainty phù hợp cluster, không coi 20.000 accounts hoàn toàn độc lập nếu chỉ có 50 tổ chức.

### 5.7. Thiết bị mới, reinstall và account switching

Không tăng `unique_users` chỉ vì một user uninstall/reinstall hoặc login Android/iOS; cần identity reconciliation theo policy, không fingerprinting vượt consent. Offline guest events có thể không liên kết được account; ghi `unknown_identity` hoặc pre-specified attribution logic, không tự gán treatment từ last app open.

### 5.8. Ba phép phân tích

| Phân tích | Mẫu số | Lợi/hại |
| --- | --- | --- |
| ITT | Tất cả units eligible assigned | Giữ randomization, gồm delivery failures |
| Treatment-on-exposed | Đã nhận/nhìn treatment | Hữu ích debug, dễ selection bias |
| Per-protocol | Tuân thủ treatment | Có thể lệch nặng vì behavior là post-treatment |

Đừng báo “treatment làm conversion tăng 50%” nếu chỉ lấy users đã nhấn nút treatment làm mẫu số, trong khi control được tính toàn bộ người dùng.

### 5.9. Một release bug có thể phá thí nghiệm

Nếu Android bản B crash ở API 26 trước khi ghi assignment, bảng analytics chỉ còn survivors nên metrics B có vẻ tốt. Cần đối chiếu **server assignment ledger với app initialization/OS vitals** và account cohorts; guardrails crash/ANR phải chạy song song growth metrics.

## 6. Metric contract: định nghĩa một kết quả trước khi đếm

### 6.1. Metrics không phải tên event

Một Firebase event tên `first_inspection_saved` chỉ là tín hiệu instrumentation. Business metric **verified activation within 7 days** đòi hỏi server xác minh account, operation hợp lệ, idempotency và điều kiện thời gian. Metric contract phải nói nguồn, grain, bộ lọc, success condition và treatment of missing data.

### 6.2. Mẫu hợp đồng chỉ số

~~~yaml
# Specification nội bộ; không phải Google Analytics API.
metric_id: "verified_activation_7d_v1"
unit: "assigned_eligible_account"
numerator: "distinct assigned accounts with >=1 accepted first inspection"
denominator: "all eligible randomized accounts"
time_origin: "assigned_at_utc"
success_time: "server_accepted_at_utc"
window: "[assigned_at, assigned_at + 7 days)"
dedup: "account_id + canonical inspection_id + operation_id"
data_source: "server_business_event_ledger"
late_ingest_grace: "2 days after window end for pipeline arrival only"
exclusions: "test/fraud accounts identified before assignment"
missing_data: "not silently dropped; publish completeness diagnostics"
version: 1
approvals: ["Data", "Product", "Backend", "Privacy"]
~~~

**Quan trọng:** thời gian 2 ngày ở đây chỉ là **grace cho event đã phát sinh/được server accept trong cửa sổ**, không mở rộng window thành 9 ngày. Một operation thực sự server accept sau ngày thứ 7 **không** được tính theo metric contract này; có thể xem sensitivity metric khác được pre-register.

### 6.3. Đếm theo users, không theo events

Nếu một user hoàn thành ba phiếu đầu trong cùng ngày, activation numerator vẫn chỉ **1 account**. Nếu app retry cùng `operation_id` năm lần, server xử lý idempotent; năm HTTP attempts không tạo năm activations. Nếu user có Android+iOS, account vẫn là một unit nếu assignment theo account.

### 6.4. Conversion rate

\[
\operatorname{CR}_{g}
=\frac{\#\{\text{assigned accounts in }g\text{ đạt verified activation}\}}
{\#\{\text{eligible assigned accounts in }g\}}.
\]

Cho control 2.000/10.000 và treatment 2.300/10.000, \(CR_A=0,20\), \(CR_B=0,23\). Tính tử và mẫu từ **cùng snapshot/cohort/as-of**; không lấy denominator `installs` từ MMP, numerator `purchases` từ backend rồi gọi đó là activation rate.

### 6.5. Absolute lift và relative lift

\[
\Delta_{\mathrm{abs}}=(CR_B-CR_A)\times100
\quad \text{(điểm phần trăm)}.
\]

\[
\Delta_{\mathrm{relative}}
=\frac{CR_B-CR_A}{CR_A}\times100\%.
\]

Ở đây: **+3 điểm phần trăm** và **+15% relative**, không viết “tăng 15 điểm phần trăm”. Nếu baseline \(CR_A=0\), relative lift không xác định; dùng absolute difference và cách diễn giải khác, không chia cho 0.

### 6.6. Conversion window và decision horizon

Định nghĩa 7 ngày từ assignment khác 7 ngày từ lần đầu mở hoặc từ exposure. Nếu treatment làm app mở sớm hơn, đổi origin từ assignment sang first open sau khi nhìn kết quả có thể tạo bias. Decision horizon phải cho phép đủ users đạt cửa sổ và có các dữ liệu trễ được xác định trước.

### 6.7. Nguồn event và trạng thái

| Event | Có tính vào verified activation? | Vì sao |
| --- | --- | --- |
| `signup_screen_open` | Không | Chỉ view UI |
| `account_created_local` | Không | Chưa auth/server verified |
| `inspection_draft_saved_local` | Không theo contract | Có thể offline/chưa accepted |
| `inspection_upload_attempt` | Không | Attempt không là thành công |
| `inspection_accepted_server` | Có khi hợp lệ, trong 7d | Server authoritative |
| `inspection_accepted_server` retry duplicate | Một lần | Idempotent/account distinct |
| `inspection_rejected_unauthorized` | Không | AuthZ invalid |

### 6.8. Cơ chế chống gian lận

Client có thể tự gửi `activation_complete=true`, nên metric giá trị cao phải lấy server record đã authenticate/authorize, validate schema, idempotent và chống replay. Event analytics của client hữu ích để chẩn đoán funnel, không tự là nguồn sự thật cho unlock entitlement hoặc thanh toán.

### 6.9. Không coi unknown là failure một cách vô thức

Mất mạng, revoked consent hoặc telemetry SDK init fail có thể làm client event missing; nhưng nếu server ghi `accepted` vẫn cần tính activation. Nếu server không nhận request vì offline, business definition có thể chưa đạt; cần báo **offline pending** như guardrail và sensitivity, không giả người đó đã hoàn thành server-confirmed.

### 6.10. Hợp đồng chỉ số phải được quản trị

Đổi metric v1→v2 (ví dụ cho phép late server acknowledgement sau 7d) cần version rõ, dual-run/side-by-side và phân tích lại **cả A lẫn B**. Không update dashboard metric silently chỉ để treatment có lift lớn hơn.

## 7. Retention: ngày nào, hành động gì, cohort nào?

### 7.1. Retention không đồng nghĩa app còn cài

Một app có thể tồn tại trên điện thoại nhưng không được mở, hoặc user mở nhưng không tạo giá trị. **Product retention** nên định nghĩa bằng một hành động có ích và hợp lệ (xem/tiếp tục phiếu, lưu local draft, gửi bản kiểm tra) tùy sản phẩm, thay vì chỉ dựa `app_open`. Có thể báo song song app-open retention với business-action retention, ghi tên rõ.

### 7.2. Ba định nghĩa thường gặp

| Tên | Định nghĩa | Cảnh báo |
| --- | --- | --- |
| D1 exact-day | Có hoạt động vào calendar day +1 | Phụ thuộc timezone/work shift |
| D7 exact-day | Có hoạt động vào calendar day +7 | Không phải “ít nhất một lần trong 7 ngày” |
| Rolling 7-day | Có hoạt động trong 7 ngày sau origin | Dễ cao hơn exact D7 |

Không trộn exact-day D7 với rolling-seven-day rồi so release; hai chỉ số có ý nghĩa khác nhau.

### 7.3. Contract cho case

Trong `EXP-ONB-42`, **D7 retention = account có ≥1 hành động sản phẩm đã được xác minh trên server vào calendar UTC date thứ 7 sau `assigned_at_utc`**, denominator là accounts randomized đã đủ cửa sổ D7 và ingestion grace. Nếu công việc ngoài hiện trường offline, hành động ngày D7 nhưng upload ngày D9 có thể không thỏa server-day metric; một sensitivity metric theo event occurrence time được đánh giá riêng với clock-skew/fraud guards.

### 7.4. Cửa sổ đủ trưởng thành

Một user assigned lúc 23:55 UTC hôm nay **không** thể có dữ liệu D7 vào ngày hôm sau. Nếu experiment vẫn đang nhận mới, báo retention chỉ trên **matured cohorts**, kèm số lượng matured mỗi nhóm và so kiểm SRM; không tính users chưa đủ 7 ngày thành 0 retention.

### 7.5. Retention trong case

\[
R_{D7,A}=3.000/10.000=30\%,
\qquad R_{D7,B}=3.150/10.000=31,5\%.
\]

Absolute effect = **+1,5 điểm phần trăm**, relative = **+5%**. Đây là điểm ước lượng; cần confidence interval và policy multiple testing trước kết luận là improvement chắc chắn.

### 7.6. D1/D7/D30 là ba câu hỏi riêng

D1 có thể tăng vì notification thúc đẩy app mở, D7 không đổi và D30 giảm do người dùng thấy bị làm phiền. Chỉ nhìn “day-one engagement +30%” có thể chọn sai treatment. Cần theo dõi retention dài hơn, notification opt-out, app uninstall và support tickets.

### 7.7. Survivorship và attrition

Nếu Android variant B crash ở một OS, users có thể không mở lại và không gửi telemetry. Chỉ đo retention trong “users có ít nhất một analytics event sau treatment” là survivor bias. Assignment ledger + backend/source coverage giúp giữ mẫu số; nhóm thiếu dữ liệu không bị bỏ lặng.

### 7.8. Multi-device retention

U7 mở app trên Android D7 và iPad D7: nếu random theo account, numerator vẫn là **một retained account**. Không cộng iOS + Android daily users rồi gọi là unique accounts, trừ khi reconciliation identities có quyền và đúng privacy disclosure.

### 7.9. Dormancy và seasonality

Field Inspection có lịch làm việc theo ca/ngày trong tuần: D7 rơi ngày nghỉ có thể khác D6/D8. Khởi động experiment đồng thời 2 nhóm và chờ qua chu kỳ tuần giúp giảm calendar bias; so D7 theo UTC và thời điểm assigned group, không trộn cohort phát sinh ở các tuần khác nhau.

### 7.10. Chỉ số giữ chân làm guardrail

Một treatment tăng activation nhưng làm D30 retention giảm đáng kể có thể không là growth bền vững. Pre-register threshold non-inferiority, ví dụ “không giảm D7 quá 1 điểm phần trăm” nếu sản phẩm cho phép; cần confidence bounds, không chỉ nhìn treatment point estimate trên 0.

## 8. Doanh thu đã đối soát: từ event mua tới sổ giao dịch hợp lệ

### 8.1. Không lấy nút “Mua” làm revenue

Tại thời điểm user nhấn mua, giao dịch có thể **pending, failed, approved, refunded, charged back, revoked, renewed hoặc canceled**. App client event chỉ là UX step. Dữ liệu có giá trị phải đối chiếu với **store/PSP transaction truth**, backend entitlement, kế toán/finance theo chính sách được phê duyệt.

### 8.2. Các loại doanh thu

| Tên | Gợi ý định nghĩa | Không được đánh đồng |
| --- | --- | --- |
| Gross billings | Giá trị giao dịch trước điều chỉnh | Net revenue |
| Verified purchases | Giao dịch được store/backend xác thực | Cash settled |
| Recognized revenue | Theo nguyên tắc accounting nội bộ | Cash collected |
| Net recognized revenue | Recognized trừ các reversals phù hợp | Profit/contribution |
| Net proceeds | Store/payment settlement sau adjustments/fees theo báo cáo | Product revenue không điều chỉnh |
| ARPU experiment | Revenue / all randomized users | ARPPU chỉ paying users |
| Incremental contribution | Incremental revenue × margin hoặc trừ incremental costs đúng loại | Attributed ROAS |

Không có một công thức “net revenue” chung cho mọi mô hình: cần định nghĩa rõ VAT/sales tax, fees, refunds, chargebacks, FX, recognition timing, subscription deferrals, business contracts và thời kỳ khóa sổ.

### 8.3. StoreKit/App Store Server

Với giao dịch IAP iOS, backend có thể xác minh signed transaction/subscription states và cập nhật khi refund/revocation qua App Store Server API/Notifications. `Get Transaction History` có thể trả cả giao dịch bị refund/revoked; không coi mọi record lịch sử là doanh thu còn hiệu lực. Dedupe theo transaction ID/original transaction ID tùy nghiệp vụ và sự kiện, tránh double count renewals hoặc subscription upgrade proration.

### 8.4. Google Play Billing/Developer API

Với Play Billing, purchase token và state cần được backend verify và acknowledge/consume theo loại sản phẩm. **Real-time Developer Notifications (RTDN)** thông báo **state changed**, không thay query Developer API để lấy state mới nhất. Google Play Voided Purchases/API & refund info giúp xử lý refunds/revocations; không cộng event RTDN với purchase ledger thành hai doanh thu.

### 8.5. Không nhầm subscription entitlement và cash

Một subscriber active ở ngày D7 có thể được dùng trial miễn phí, có renewal future, đã refund hoặc đang grace period. **Active entitlement** không tự bằng 1 tháng net revenue thu được; subscription metrics cần cohort revenue policy và các lifecycle states.

### 8.6. Mô hình event ledger đề xuất

~~~text
store_transaction_id     (stable unique, access-controlled)
store_name               (APP_STORE / GOOGLE_PLAY / PSP)
product_id               (internal mapped to catalog)
order_type               (purchase / renewal / refund / revocation)
original_transaction_id  (subscription lineage if applicable)
account_join_key         (authorized pseudonymous mapping)
event_at_utc
received_at_utc
verified_at_utc
effective_at_utc
currency_code
gross_amount_minor
tax_adjustment_minor
fee_adjustment_minor
refund_adjustment_minor
net_revenue_minor
ledger_revision
source_document_id
~~~

Các điều chỉnh phải theo **ledger policy**, không lấy field giả định bên trên làm API schema của Apple/Google. Transaction IDs và payment metadata có thể là dữ liệu nhạy cảm; truy cập cần quyền và retention.

### 8.7. Revenue theo account assignment

\[
\operatorname{RevenuePerAssignedUser}_g
=\frac{\sum_{u\in g}\operatorname{NetRevenue}_{u,[0,30d)}}
{\#\{\text{randomized eligible accounts in }g\}}.
\]

Bao gồm **users có revenue=0**, không chỉ payers. Nếu đối soát 400 triệu/10.000 và 430 triệu/10.000, effect = **+3.000 VND per assigned account**; một thay đổi số người trả tiền/paywall có thể làm ARPPU biến động theo hướng ngược ARPU.

### 8.8. Refund lag và khóa sổ

Nếu refund được xử lý ngày 45 cho purchase ngày 5, metric 30d sẽ thay tùy **as-of reporting** và chính sách restatement/cut-off. Không gọi số 30d “final” ngay sau ngày 30 nếu refunds/chargebacks có thể đến sau. Cần tách **revenue in window**, **adjustments as of T+N** và snapshot version; mọi nhóm áp cùng policy.

### 8.9. Currencies và đơn vị

Không cộng thẳng USD 100 và VND 100.000 rồi gọi tổng 100.100. Chuẩn hóa currency theo FX policy (transaction-date, daily rate hay settlement-date), minor units, rounding và taxes; báo cả native currency và VND/USD report currency nếu phù hợp. Với số tiền VND trong bài coi là **đã chuẩn hóa VND** theo cùng quy tắc, không tự áp FX.

### 8.10. Trước khi đọc dashboard revenue

Kiểm store sandbox vs production, delayed billing, duplicates, pending, refunded, negative adjustments, account mappings, recognition, financial cut-off và conversion events. Chỉ số đầu vào chưa đối soát phải đánh **PRELIMINARY**, không dùng làm lời khẳng định P&L cuối.

## 9. Đối soát sự kiện ứng dụng, backend và giao dịch cửa hàng

### 9.1. Event reconciliation khác chỉ “join hai bảng”

Một event có thể bị client gửi trùng, app reinstall tạo ID mới, đồng hồ thiết bị sai, người dùng mất mạng hoặc store gửi thông báo lặp. Đối soát cần **canonical IDs, time semantics, state transitions, idempotency, late arrivals, discrepancy reason và audit** — không được chỉ join theo email hoặc timestamp gần nhau.

### 9.2. Ba ledger tách biệt

~~~text
assignment_ledger:   one row per experiment_id + account_id.
business_ledger:     one canonical accepted event per operation_id.
revenue_ledger:      one reconciled transaction state + adjustments.
~~~

Raw client events/attribution postbacks giữ ở tầng staging riêng để QA, không cộng trực tiếp vào verified outcomes.

### 9.3. Tình huống một operation nhiều retries

Client offline tạo `operation_id=op82`, gửi khi reconnect 3 lần vì timeout. Backend xử lý một lần, trả accepted/already-processed. **Activation count = 1**, **upload attempts = 3**, **successful business operations = 1**, **local user = 1**. Nếu pipeline group theo request_id, conversion sẽ bị thổi phồng.

### 9.4. Tình huống một transaction nhiều signals

iOS client ghi `purchase_success_ui`, App Store Server Notification báo transaction, API transaction history trả cùng transaction, finance settlement đưa vào report. Đây là **một purchase lifecycle** nhiều tín hiệu, không phải bốn purchases. Cần unique/lineage keys, source priority và reconciliation.

### 9.5. Reconciliation status taxonomy

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| MATCHED | Client/backend/store cùng chỉ một event hợp lệ | Có thể tính theo policy |
| CLIENT_ONLY | App báo thành công nhưng server không có | Điều tra offline/false success |
| SERVER_ONLY | Server accepted nhưng analytics client thiếu | Khôi phục analytics nếu phù hợp |
| STORE_PENDING | Purchase chưa finalized | Không book recognized revenue |
| REFUNDED/REVOKED | Entitlement/value thay đổi | Áp adjustments |
| DUPLICATE | Nhiều bản sao một canonical operation | Dedupe, cảnh báo |
| OUT_OF_WINDOW | Event hợp lệ nhưng sai window | Không tính primary, có thể sensitivity |
| UNKNOWN | Thiếu identity/state/permission | Không bịa outcome |

### 9.6. Data warehouse grain

Một join `assignment (1) × client_events (N) × transactions (M)` có thể thành \(N\times M\) rows và nhân doanh thu. **Pre-aggregate** outcomes đúng grain `account_id + experiment_id` trước join; audit unique keys/multiplicity. Với transactions cần xử lý renewals/adjustments trước khi sum per account.

### 9.7. Snapshot và lineage

Kết quả evaluation nên ghi `event_data_as_of`, `store_data_as_of`, `exchange_rate_version`, `metric_contract_version`, `query_commit_sha`, `sample_ratio_check` và reconciliation coverage. Nếu store backfill một refund, tạo report revision hoặc restatement có audit, không lặng lẽ sửa decision memo cũ.

### 9.8. Không ép khớp 100% hai nguồn khác population

Attribution postbacks, unique users và store revenue không nhất thiết có mapping 1:1 do privacy, app reinstall, offline/unknown ID và định nghĩa khác. Mục tiêu không phải “attribution installs phải bằng account signups”; mục tiêu là **giải thích difference** và tránh dùng nó để kết luận causal.

## 10. Dữ liệu ngoại tuyến: event time, receive time và giới hạn công bằng

### 10.1. Offline-first làm kết quả đến muộn

Trên Android/iOS, người dùng có thể lưu draft vào Room/SwiftData lúc 15:00 ngày D6, mất mạng tới D9 rồi mới gửi. Analytics event có `occurred_at=D6` và `received_at=D9`; backend accepted_at=D9. Nếu contract activation dựa **server-accepted within 7d**, event này không tính activation; nếu contract dựa **verified local action occurred within 7d, received within grace**, có thể tính nếu trust/integrity cho phép.

### 10.2. Thiết kế hai metrics có tên riêng

1. `server_activation_7d_v1`: server accepted trước `assigned+7d`.
2. `verified_action_occurrence_7d_with_grace_v1`: action được ký/kiểm, occurred trong 7d, nhận trước pre-registered grace; cần chống clock tampering/replay.

Đừng đưa hai metrics lên cùng chart dưới nhãn “Conversion D7” mà không biết contract.

### 10.3. Clock skew

User đổi giờ hệ thống hoặc app khởi chạy offline không có server time sync; client `occurred_at` có thể sai ±giờ/ngày. Dùng server-issued session epoch/monotonic elapsed khi khả thi, bounding và event verification, làm sensitivity. **Không** tin tuyệt đối client timestamp để tự cấp reward/money entitlement.

### 10.4. Snapshot watermark

Nếu mọi assigned accounts đủ 7d nhưng 12% thiết bị thường đồng bộ trễ 3d, report ở T+7 có thể đánh treatment offline là failed. Cần dữ liệu maturity/ingestion watermark theo platform/variant và pre-registered late-data policy. Cho revenue còn phải đợi các điều chỉnh refunds/voids theo vòng đời.

### 10.5. Offline backlog khác churn

Nếu B khiến user tạo nhiều phiếu offline nhưng chưa sync, D7 server retention có thể thấp tạm thời, trong khi local activity tăng. Không ép “mất mạng = churn”; báo **offline action diagnostic**, **sync completion** và **server verified retention** riêng, không thay primary sau khi thấy kết quả.

### 10.6. Account merge và đồng bộ chéo thiết bị

Một anonymous install Android mở app rồi login cùng user U7 trên iPad, tạo hai client streams. Việc hợp nhất cần authorization, chính sách identity và dedup ổn định; **không** liên kết thiết bị bằng fingerprint/IDFA trái consent để tăng được số user hay gán attribution.

### 10.7. Chặn loss dữ liệu trong thử nghiệm

Assignment/config experiment không được làm mất pending commands khi switching variant, logout hoặc process death. Feature B có thể tăng activation nhưng **xóa 200 pending của U7** — hard failure trước mọi significance test. A/B testing không cho phép hy sinh dữ liệu user để tối ưu conversion.

### 10.8. Offline event QA

~~~text
Given account U7 assigned treatment B,
      1000 local records and 200 pending operations.
When save an inspection offline on day 6,
     kill process and relaunch,
     reconnect on day 9.
Then local data survives, server dedupes the command;
     analytics records occurred/received/accepted timestamps;
     server_activation_7d_v1 excludes acceptance on day 9;
     verified_occurrence_7d_with_grace follows its separate policy;
     no raw inspection payload leaks to analytics.
~~~

### 10.9. Điều kiện không đủ dữ liệu

Nếu consent/SDK outage khiến active users biến mất khỏi client event stream, kết quả D7 nhận từ client SDK không được tự coi complete. Phải báo coverage, kiểm server-side signals, phân tích sensitivity/missingness và có thể kết luận **INCONCLUSIVE**.

## 11. iOS: AdAttributionKit, SKAdNetwork và giới hạn privacy postbacks

### 11.1. Postback là tín hiệu attribution có điều kiện

Apple **AdAttributionKit** và hệ sinh thái **SKAdNetwork** hỗ trợ đo quảng cáo mà giảm việc theo dõi người dùng trực tiếp. Postbacks ghi thông tin về ad impression/install hoặc re-engagement theo phiên bản OS/framework, conversion window và các ngưỡng riêng tư. Những postbacks này **không phải** một hàng “user ID + 1 purchase đã thanh toán” để join tùy ý vào account ledger.

### 11.2. Nhiều mốc khác nhau

Ad impression, click, download, first launch, conversion value update và postback receive time có thể ở những ngày khác nhau. Apple áp time windows và delayed postbacks; vì vậy biểu đồ nhận postbacks hôm nay không tự là “người đã cài hôm nay”. Khi tính incremental acquisition, phải dùng cohort time và causal experiment phù hợp.

### 11.3. Privacy tiers và giá trị null

Tùy số lượng và điều kiện crowd anonymity/privacy, postback có thể thiếu conversion value, source app ID hoặc độ chi tiết campaign. **Null không đồng nghĩa user không chuyển đổi**, cũng không được tự điền 0 revenue. Cần giữ `unknown/suppressed` và theo dõi tỷ lệ mất thông tin theo cohort; không dùng fingerprinting để phá cơ chế bảo vệ.

### 11.4. Winning và nonwinning signals

AdAttributionKit có thể phát postbacks theo quy tắc nhận credit cho impression thắng và một số impression không thắng tùy API/OS. Không cộng mọi winning/nonwinning như “số installs độc lập”. Định nghĩa count dựa postback semantics và loại event, kiểm duplication/interoperability với SKAdNetwork nếu dùng cả hai.

### 11.5. Conversion value không phải tiền mặt

Một conversion value/coarse tag có thể mã hóa mốc “đã mở app”, “đã hoàn tất onboarding”, “đã kích hoạt thử” hoặc purchase bucket; nó không chứng minh giao dịch được store xác minh, không biết refunds và không có user-level join đầy đủ. Với revenue thực phải đối soát App Store Server API/finance policy qua account mapping hợp lệ **không làm mất anonymity**.

### 11.6. ATT và quyền riêng tư

App Tracking Transparency áp dụng khi app/SDK thực hiện **tracking theo định nghĩa Apple**. Không mặc định có IDFA hay quyền ghép dữ liệu xuyên ứng dụng nếu user không cho phép; cũng không lách bằng device fingerprint. AdAttributionKit được thiết kế để hỗ trợ attribution bảo vệ privacy và không cấp quyền đọc PII chỉ vì marketing muốn tính ROAS.

### 11.7. Các câu hỏi cần hỏi khi thấy attributed installs iOS tăng

- Có thay OS coverage/ad network integration, postback mapping, campaign taxonomy hoặc attribution window không?
- Installs được report là install hay redownload/reengagement?
- Các postbacks có cùng event period và delayed ingestion policy không?
- Null/suppressed values có thay giữa treatment/control hay regions không?
- Treatment có thực sự áp cho user **trước** outcome được attribution không?
- Server verified accounts/activation/retention/revenue có tăng tương ứng không?

### 11.8. Không áp mô hình last-click làm kiểm định causal

Last-click attribution trả lời “điểm chạm nào nhận credit theo rule”, không cho biết outcome đã xảy ra nếu không thấy quảng cáo. Với campaign incrementality, dùng holdout/geo experiment hoặc causal design có validity checks; không gọi thay đổi `attributed_installs` là lift trực tiếp.

### 11.9. Link tham khảo chính thức

Apple: https://developer.apple.com/documentation/adattributionkit và https://developer.apple.com/app-store/ad-attribution/. Các thời lượng, OS eligibility và parameter schemas có thể thay đổi; trước triển khai phải kiểm đúng API/OS versions. Không hardcode logic marketing từ một snapshot hướng dẫn.

## 12. Android: Play Install Referrer và giới hạn suy luận

### 12.1. Play Install Referrer là gì?

**Google Play Install Referrer API** cung cấp thông tin referral liên quan một cài đặt từ Play khi khả dụng, như referrer string, click và install begin timestamps. Đây là **tín hiệu nguồn cài đặt**, không chứng minh một user đã tạo account/mua hàng hoặc nguồn ấy đã tạo incremental outcome.

### 12.2. Đọc một lần và kết nối an toàn

Android app dùng Play Install Referrer library phù hợp để kết nối dịch vụ Play, xử lý async callbacks/error codes, lấy details khi có, sau đó đóng connection. Theo tài liệu Google Play, thông tin có thể được cung cấp trong **90 ngày** sau install và không đổi trừ khi reinstall; kiểm policy/version hiện hành. Không gọi API trong vòng lặp mỗi screen và không giả Play service luôn available.

### 12.3. Không tin referrer như authority của purchase

Referrer có thể chứa campaign/medium/click metadata, nhưng **không** dùng referrer text để cấp admin entitlement, trả thưởng tiền hoặc quyết định đã nhận thanh toán. Các referrals có thể bị sai/giả từ đường ngoài/partner; backend cần verify eligibility, anti-abuse, referral redemption và purchase separately.

### 12.4. Sample Kotlin có xử lý lifecycle

~~~kotlin
import android.content.Context
import com.android.installreferrer.api.InstallReferrerClient
import com.android.installreferrer.api.InstallReferrerStateListener

fun readPlayInstallReferrer(
    context: Context,
    onResult: (String?) -> Unit
) {
    val client = InstallReferrerClient.newBuilder(context).build()
    client.startConnection(object : InstallReferrerStateListener {
        override fun onInstallReferrerSetupFinished(responseCode: Int) {
            try {
                if (responseCode == InstallReferrerClient.InstallReferrerResponse.OK) {
                    val details = client.installReferrer
                    // Parse/allowlist only campaign dimensions; no raw tokens.
                    onResult(details.installReferrer)
                } else {
                    onResult(null)
                }
            } catch (e: Exception) {
                onResult(null)
            } finally {
                client.endConnection()
            }
        }
        override fun onInstallReferrerServiceDisconnected() {
            // Retry later with bounds if business logic requires it.
        }
    })
}
~~~

Đoạn code chỉ minh họa lifecycle client, **chưa** có retry policy, dedup/one-time persisted flag, safe parsing, ownership hoặc consent handling. `onResult` không được gửi raw query string chứa dữ liệu nhạy cảm vào analytics. Trong production nên giới hạn kích thước, xác thực cấu trúc, lưu campaign allowlist và bảo đảm callback/connection cleanup khi async error/lifecycle.

### 12.5. Reinstall tạo bẫy đo lường

Google Play Install Referrer có thể thay sau reinstall; một user thử app nhiều lần có thể tạo nhiều installs nhưng không phải nhiều unique accounts. Nếu unit experiment là account, không được tăng denominator khi một account reinstall Android.

### 12.6. Play attribution khác Firebase conversion

Referrer từ Play, campaign attribution từ MMP, Analytics `first_open` và backend `verified_activation` có nguồn và định nghĩa riêng; không kỳ vọng số bằng nhau. Khi chênh, kiểm installs from non-Play stores, preinstalls, reinstalls, consent, SDK initialization, late event arrival và campaign click windows.

### 12.7. Chạy thử theo kênh phân phối

Debug APK sideload, Play Internal Testing, production Play và MDM có behavior/eligibility khác; không dùng một APK sideload không trả referrer để kết luận Play Install Referrer đã hỏng trên production. Kiểm app identity/package, Play account, channel và device conditions có quyền.

### 12.8. Kiểm preconditions trước causal analysis

Attribution là **covariate/diagnostic** nếu experiment random theo account **sau install**; nếu treatment ảnh hưởng acquisition, phải random trước outcome ở cấp campaign/geo/users với đủ compliance. Không gán post-install variant B làm nguyên nhân khiến quảng cáo được click trước đó.

### 12.9. Nguồn

Google: https://developer.android.com/google/play/installreferrer/library. Các version/SDK snippets trong docs có thể đổi; ưu tiên lifecycle và semantics theo phiên Google Play API thực sự được tích hợp.

## 13. MMP, campaign taxonomy và chống gian lận tăng trưởng

### 13.1. Mobile Measurement Partner (MMP)

MMP tổng hợp tín hiệu install/open/campaign và dùng một attribution model/window để ghi credit. MMP có thể rất hữu ích cho paid marketing, nhưng các số `attributed_install`, `attributed_revenue` và `ROAS` trên MMP có thể là **ước tính/phân bổ theo rule** và khác với backend verified outcomes.

### 13.2. Mapping campaign

~~~text
campaign_id: deterministic vendor ID
campaign_name: human-readable label, may be edited
ad_group_id: stable if provider supports
creative_id: stable asset variant
channel: paid_search / paid_social / referral / organic / unknown
attribution_model: last_touch / SKAN / modeled / other
attribution_window: explicit click/view/postback windows
reporting_time_zone: explicit
currency: explicit
data_as_of_utc: explicit
~~~

Nếu rename campaign giữa experiment, **không** group bằng display name duy nhất. Một partner có thể đổi taxonomy, xử lý alias và báo history; giữ stable IDs và transform version.

### 13.3. Duplicates và overlapping reports

Một conversion có thể được hai networks tự nhận credit do lookback rules/last-click views, có thể bị MMP dedupe hoặc không tùy report. Không cộng install counts từ hai nhà quảng cáo rồi gọi tổng unique installs mà chưa có dedup logic và privacy limits.

### 13.4. View-through attribution

User nhìn một quảng cáo nhưng không click; sau đó tự cài do nhu cầu sẵn có. View-through có thể nhận credit trong thời hạn hợp lệ mà **incremental effect không bằng 1**. Cần holdout/geo-lift để xác định phần users thực sự được kích thích bởi quảng cáo.

### 13.5. Organic cannibalization

Campaign có thể tăng paid attributed installs từ 3.500→5.100 nhưng giảm organic reported installs, trong khi tổng verified new accounts không tăng. Điều này có thể là **credit reallocation/cannibalization**, không chắc growth. Kiểm total installs, new account verification, active cohorts và signed revenue.

### 13.6. Ad fraud và incent traffic

Click injection, spoofed referrer, device farms, install/reinstall loops và incentivized fake actions có thể làm attributed installs cao. Không dựa một giá trị MMP bất thường để tăng ngân sách; kết hợp backend verified accounts, retention, anomaly detection và controls. Tránh hướng dẫn kỹ thuật gian lận thực tế; tập trung phòng vệ.

### 13.7. Công thức ROAS cần định nghĩa

\[
\operatorname{AttributedROAS}
=\frac{\text{Attributed revenue theo quy tắc partner}}
{\text{Campaign spend được ghi nhận}}.
\]

\[
\operatorname{IncrementalROAS}
=\frac{\text{Incremental reconciled revenue do quảng cáo}}
{\text{Incremental advertising spend}}.
\]

Hai tử số **không giống nhau**. Nếu chưa có holdout/causal estimate, ghi "attributed ROAS" và không tự đổi thành "incremental ROAS".

### 13.8. Chỉ số LTV/CAC

LTV cohort dựa net margin/retention/repeat purchase theo horizon, có censoring và modeled extrapolation; CAC phụ thuộc **incremental acquisition cost** và số **incremental customers** theo design. Nếu chỉ biết attributed customers, chỉ tính được một **attributed CAC**, không thể tuyên bố acquisition incrementality.

### 13.9. Khi campaign data có privacy restrictions

Không vì muốn user-level ROAS mà nối IDFA, AAID, precise location, email hashes xuyên nhà cung cấp không có cơ sở/consent. Sử dụng aggregated results, on-device privacy postbacks và experimental aggregate effects theo chính sách hiện hành.

## 14. Thống kê cho conversion: độ bất định khác điểm ước lượng

### 14.1. Effect size là điều đầu tiên cần báo

Trong case, treatment B đạt 23%, control 20%, difference **+3 điểm phần trăm** và relative +15%. Báo điểm ước lượng trước nhưng không bỏ **sample size, confidence interval, direction của guardrails**. Conversion tăng không tự có nghĩa uplift là tín hiệu chắc chắn hoặc có lợi về kinh tế.

### 14.2. Standard error gần đúng

Với hai groups **độc lập, random theo account**, mỗi group 10.000 và Bernoulli conversion:

\[
SE(\hat p_B-\hat p_A)
\approx\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+
\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Trong case: \(\hat p_A=0,20\), \(\hat p_B=0,23\), \(n_A=n_B=10.000\). \(SE\approx0,00581\) (**0,581 điểm %**).

### 14.3. Confidence interval minh họa

Wald 95% CI gần đúng: \(0,03\pm1,96\times0,00581\approx[0,0186;0,0414]\), tức **+1,86 đến +4,14 điểm phần trăm** cho conversion lift. Điều này giả định phân bổ độc lập, event reconciliation chính xác, không cluster interference, no sample-selection bias và một phép kiểm đã pre-register. Với rates hiếm hoặc sample nhỏ nên dùng phương pháp CI thích hợp khác (Wilson/Newcombe, exact/bayesian đã pre-register).

### 14.4. CI không phải xác suất hậu nghiệm

Frequentist 95% confidence interval **không** nói “có 95% xác suất true effect nằm trong đoạn cụ thể này” theo nghĩa Bayesian. Nó là procedure với coverage dài hạn dưới giả định. Nếu dùng Bayesian posterior, báo model/priors và posterior intervals khác; không đánh tráo hai ngôn ngữ để dễ truyền thông.

### 14.5. MDE và sample-size trước test

**Minimum Detectable Effect (MDE)** là effect size team muốn có khả năng phát hiện với power/alpha nhất định, không phải “hiệu quả nhỏ nhất về mặt kinh tế”. Chọn MDE từ business value, baseline và risk, tính sample size theo đơn vị randomization/cluster/traffic. Không nhìn số đã chạy rồi chọn MDE phù hợp với treatment.

### 14.6. Sequential peeking

Mở dashboard hàng giờ rồi dừng khi p-value lần đầu thấp hơn 0,05 dưới fixed-horizon test tăng false-positive rate. Dùng stopping rule cố định/pre-register hoặc **valid sequential monitoring/alpha spending/e-values** phù hợp nếu cần quyết định giữa chừng. Có thể dừng sớm vì **safety**, nhưng phải phân biệt safety-stop với kết luận efficacy có ý nghĩa thống kê.

### 14.7. SRM phải được kiểm trước p-value

Nếu điều kiện 50/50 nhưng actual assignments 9.000/11.000, đừng kết luận conversion B thắng chỉ từ rates. Kiểm randomization code, rollout targeting, event loss, identity merging, OS-specific startup crashes và anti-fraud filters. Khi assignment integrity fail, kết quả có thể phải **invalidate/rerun**.

### 14.8. Multiple comparisons

Thử 10 metrics, 8 OS strata, 12 countries và 5 retention windows rồi chỉ báo 1 chart có p<0,05 có thể tạo false discoveries. Pre-register primary outcome và một số guardrails, áp điều chỉnh/hierarchical testing nếu cần; ghi exploratory segments là **hypothesis-generating**, không confirmatory.

### 14.9. Cluster variance

Nếu random theo 30 tổ chức mà một tổ chức có 1.000 accounts, **không** coi 20.000 users là 20.000 independent units. Dùng cluster-robust CI, randomization inference hoặc hierarchical model phù hợp; effective sample size chủ yếu bị ảnh hưởng số clusters và ICC.

### 14.10. Statistical vs practical significance

Một uplift +0,1pp có thể statistically significant với triệu users nhưng không đủ bù chi phí vận hành/support; một uplift +3pp có CI tốt nhưng chi phí quá lớn cũng không có lợi. **Ship decision** phải dùng uncertainty + margin/cost + retention + guardrails, không chỉ p-value.

## 15. Doanh thu là phân phối lệch: đừng áp binomial test cho VND

### 15.1. Revenue không là biến 0/1

Hầu hết users có revenue=0, một số mua gói nhỏ, vài accounts thanh toán giá trị lớn. Tổng net revenue của 10.000 accounts có thể bị chi phối bởi vài outliers. Không dùng công thức standard error của conversion để khẳng định revenue lift +7,5% đã statistically significant.

### 15.2. Muốn CI của revenue cần dữ liệu per unit

Chỉ có aggregate 400m/430m không đủ tính variance/correlation/outlier influence. Phải có distribution `net_revenue_per_assigned_account` (có zeros), một phép tính uncertainty phù hợp (bootstrap resampling by randomized unit/cluster, robust SE, randomization inference, preplanned transformations), bảo vệ privacy, và kiểm phương pháp trước khi nhìn kết quả.

### 15.3. Không loại whales sau khi nhìn kết quả

Một user trả 100 triệu VND trong B có thể làm revenue tăng mạnh, nhưng nếu user đó có activity độc lập treatment thì inference kém ổn định. Có thể dùng **winsorized/capped metric** đã pre-register như guardrail robustness, đồng thời báo uncapped business revenue; không xóa user có revenue lớn sau khi thấy treatment thắng.

### 15.4. Refunds là negative contributions

Giả sử B có gross revenue lớn hơn A 70 triệu nhưng B cũng có refunds/chargebacks lớn hơn 40 triệu; net difference còn **30 triệu**. Nếu growth report chỉ dùng `purchase_success` sẽ báo +70 triệu và bỏ chi phí refund. Phải xử lý reversals và transaction states cùng cut-off.

### 15.5. ITT net revenue per user

Trong case, A 40.000 VND/user, B 43.000 VND/user. Delta 3.000 VND/user phản ánh net revenue theo cohort với số liệu aggregate nhưng **chưa** biết error bars. Cần báo “point estimate” và uncertainty pending, không gọi “significant +7,5%” khi thiếu per-account variance.

### 15.6. Chi phí không nằm trong revenue

Nếu B đòi thêm 50 triệu VND infrastructure/support/SDK usage mà số 430m chỉ là net revenue sau reversals, incremental contribution trước overhead chung là **−20m**. Nếu Revenue Finance đã trừ một loại chi phí, không trừ lần nữa. Hãy ghi cost taxonomy và tránh double-count fees.

### 15.7. Horizon và LTV

Experiment 30d revenue tăng chưa chắc 90d LTV tăng; nếu B thúc đẩy mua sớm rồi churn/refund cao, lifetime margin có thể âm. Không tự dự báo LTV từ một tuần đầu không có model/censoring assumptions; theo dõi cohort qua retention/subscription lifecycle và báo uncertainty.

### 15.8. Currency, tax và subscription recognition

Revenue trên Android/iOS có tax/store fee/FX/renewal grace khác nhau. Khi so variants, cần same region mix hoặc stratification, cùng conversion currency, reporting period và accounting policy. Không lấy **Store proceeds**, **billing revenue** và **GA4 estimated revenue** là ba đại lượng giống nhau.

### 15.9. Decision criteria dựa downside

Một đội có thể yêu cầu lower confidence bound của incremental contribution >0 trước khi scale lớn, hoặc chọn thử tiếp khi expected upside cao nhưng confidence còn rộng, tùy risk policy. Không ép mọi sản phẩm một ngưỡng chung; với dữ liệu nhạy cảm/data loss thì phải No-Go ngay cả nếu doanh thu dương.

## 16. Guardrails: một thử nghiệm tăng trưởng không được làm hỏng ứng dụng

### 16.1. Outcome chính và hard constraints phải tách

Một variant làm activation tăng 15% tương đối nhưng gây crash hoặc làm mất các thao tác chưa đồng bộ có thể không được triển khai. Trong mobile, một UI mới có thể làm user chấp nhận quyền nhạy cảm do hiểu sai hoặc gửi data U7 sang tài khoản U8. Đây là **hậu quả nghiêm trọng**, không được đổi thành “trade-off hợp lệ” chỉ vì attributed installs tăng.

### 16.2. Các nhóm guardrail

| Nhóm | Đo bằng gì | Kiểu quyết định |
| --- | --- | --- |
| Data integrity | Lost outbox, duplicate accepted operations | Hard No-Go khi phát hiện |
| Authorization | Cross-account access, token leakage | Security escalation |
| Privacy | Unconsented tracking/permission misuse | Hard compliance gate |
| Stability | Crashed users, ANR/hang, startup errors | Severity/threshold |
| Offline UX | Sync backlog age, draft save success | Safety + degradation budget |
| Performance | p95 startup/save/sync latency | Non-inferiority threshold |
| Retention | D7/D30 verified business activity | Pre-registered trade-off |
| Business | Refunds, support volume, net contribution | Economic assessment |

### 16.3. “Không có reports mất dữ liệu” không là PASS

Client có thể không gửi telemetry do offline, consent/SDK failure hoặc process kill. Hard integrity cần tests từ binary cũ→mới, database/outbox invariants và server reconciliation; **absence of evidence** không đủ. Với U7, kiểm 1.000 records và 200 pending bằng fixture synthetic, không trích raw production database.

### 16.4. Thử nghiệm dựa vào camera/location

Nếu onboarding B đề xuất bật location/camera sớm, tỷ lệ activation có thể đổi do permission prompt timing. Quyền runtime trên Android/iOS phải xin đúng lúc, có rationale và fallback, không dùng psychological dark pattern để tăng conversions; App Privacy/Play Data safety phải phản ánh SDK data usage thực.

### 16.5. Notification fatigue

B nhắc user qua push có thể tăng D1 opens nhưng tăng opt-outs, uninstall, negative reviews hoặc làm gián đoạn thao tác hiện trường. Guardrails cần notification opt-out, delivery/click, D7/D30, user complaints và các biến thể Focus/Android channels. Không tự gửi push trong khi user chưa consent.

### 16.6. SLI population khác nhau

Android vitals bao phủ một tập Play-eligible/opt-in devices; iOS MetricKit/Xcode và Firebase Crashlytics có sampling/privacy/reporting khác. Đừng so `crash-free 99,8%` trên một provider với `99,5%` provider khác rồi suy effect. Chọn cùng source/definition/OS/cohort khi so variant.

### 16.7. Guardrail nên có owner và trigger

~~~yaml
# Mẫu lập kế hoạch, không phải alert đã triển khai.
experiment_id: "EXP-ONB-42"
guardrail_id: "NO_LOST_OUTBOX"
measurement: "synthetic_upgrades_and_server_reconciliation"
zero_tolerance_for_confirmed_loss: true
owner: "Mobile + Data"
action_on_confirmed_violation: "PAUSE_AND_ESCALATE"
coverage_status: "NOT_RUN"
~~~

### 16.8. Phân loại “không đủ bằng chứng”

Nếu không có metric crash/ANR trên iOS beta vì tester chưa đồng ý diagnostic sharing, trạng thái là **UNKNOWN/INSUFFICIENT_COVERAGE**, không phải PASS. Thêm QA devices/synthetic tests và báo coverage khi quyết định.

### 16.9. Theo dõi guardrails sau rollout

Ngay cả khi A/B test PASS, lúc rollout treatment 100% có thể tác động khác do OS/device/lifecycle mix và backend scale. Monitor incremental adoption, crash, latency, offline queues, revenue/refunds và client version; có kill switch nếu tính năng thiết kế an toàn.

## 17. Economics: tăng doanh thu không đồng nghĩa tăng lợi nhuận

### 17.1. Phân biệt mức tiền

`400m vs 430m` là net revenue theo **định nghĩa đã đối soát**, chưa trừ treatment-specific cloud/support costs 50m. Không suy directly rằng công ty đã lãi thêm 30m; cần finance confirm margin và accounting policy.

### 17.2. Công thức contribution đơn giản

\[
\Delta \operatorname{Contribution}
= n_B(\overline R_B-\overline R_A)
-\Delta \operatorname{VariableCosts}_B
-\Delta \operatorname{AcquisitionCosts}_B
\]

chỉ hợp lệ nếu revenue/cost cùng kỳ và treatment effect extrapolation có ý nghĩa. Trong case synthetic không có thêm acquisition spend nên \(\Delta\operatorname{Contribution}=30m-50m=-20m\) VND, **trước overhead chung và uncertainty**.

### 17.3. Tại sao ROAS có thể đẹp còn economics xấu?

Partner báo attributed installs +45,71%, có thể gán credit cho organic/reinstall. Nếu thực tế random account cohort không tăng new users mà chỉ tăng conversion, attributed install metric không phản ánh extra buyers; revenue/user tăng 3.000 VND nhưng cloud/support tăng 5.000 VND/user, incremental contribution = **−2.000 VND/user**.

### 17.4. Chi phí nào tính thêm?

Chỉ **incremental** costs do B gây: API calls, file storage, media processing/AI SDK usage, support tickets, payments fees chưa bị trừ trong revenue definition, marketing spend nếu treatment là campaign. Fixed sunk costs không tự tính như new costs trừ khi decision policy yêu cầu; tránh double count store commissions.

### 17.5. Break-even

Để bù 50m VND incremental cost trên 10.000 B users, cần tăng **ít nhất 5.000 VND net revenue/user** (nếu margin thêm 100% trước các chi phí khác); hiện mới tăng 3.000, thiếu 2.000 mỗi user. Nếu incremental contribution margin chỉ 60%, break-even gross revenue increase còn cao hơn: \(50m/(10.000\times0,6)\approx8.333,33\) VND/user trước assumptions khác.

### 17.6. Revenue per user vs conversion rate

Activation +3 điểm phần trăm không tự tạo tương ứng 3% doanh thu; converted users có thể dùng miễn phí, giảm purchases sau này hoặc refunds nhiều hơn. Khi thiết kế mô hình, tách funnel `assigned→activated→retained→payer→recognized net revenue`, nhưng đừng nhân các tỉ lệ có denominator/censoring khác rồi gọi tổng effect causal.

### 17.7. Hiệu ứng theo platform

Google Play/App Store có revenue share/fees/tax/FX và tập customer khác. Có thể B lợi Android nhưng không lợi iOS; cần report platform-specific results đã pre-register và overall population-weighted ITT. Không chọn platform thắng rồi áp 100% mọi OS nếu có hiệu ứng âm ở một cohort lớn.

### 17.8. Long-term value

Nếu onboarding giúp user hoàn tất phiếu đầu nhưng không làm họ quay lại, incremental LTV sau 90d có thể thấp. Một mô hình LTV dự phóng cần dữ liệu retention dài hạn, discount, churn, subscription renewal và uncertainty; ghi `modeled/provisional`, không nhập forecast vào bảng actual realized revenue.

### 17.9. Decision memo phải ghi downside

Ví dụ “activation likely improves, revenue point estimate +7,5%, but incremental operating contribution −20m and revenue CI not yet computed” rõ hơn “partner attribution +45,7%, nghiệm thu thành công”. Người ra quyết định cần biết **trade-off**, không chỉ một KPI đẹp.

## 18. SQL đối soát bằng đúng grain và đúng cửa sổ

### 18.1. Các bảng minh họa

Giả định PostgreSQL:

~~~sql
-- DDL minh họa: chỉ field tối thiểu, không dùng trên production.
CREATE TABLE experiment_assignment (
  experiment_id TEXT NOT NULL,
  account_key TEXT NOT NULL,
  variant TEXT NOT NULL,
  assigned_at_utc TIMESTAMPTZ NOT NULL,
  eligible_at_assignment BOOLEAN NOT NULL,
  PRIMARY KEY (experiment_id, account_key)
);

CREATE TABLE accepted_inspection (
  account_key TEXT NOT NULL,
  operation_id TEXT NOT NULL,
  accepted_at_utc TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (account_key, operation_id)
);

CREATE TABLE verified_activity (
  account_key TEXT NOT NULL,
  event_id TEXT NOT NULL,
  accepted_at_utc TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (account_key, event_id)
);
~~~

Đây là **lược đồ tập luyện**, không là DB schema/identity policy thật. `account_key` là mapping pseudonymous có quyền, không phải email hoặc purchase token public.

### 18.2. Query verified activation ITT

~~~sql
-- :as_of_utc là timestamp báo cáo đã gồm 2 ngày ingest grace.
-- Không chỉ đếm accounts có events: giữ cả non-converters.
WITH matured AS (
  SELECT experiment_id, account_key, variant, assigned_at_utc
  FROM experiment_assignment
  WHERE experiment_id = 'EXP-ONB-42'
    AND eligible_at_assignment = TRUE
    AND assigned_at_utc + INTERVAL '9 days' <= :as_of_utc
),
per_account AS (
  SELECT
    a.account_key,
    a.variant,
    EXISTS (
      SELECT 1
      FROM accepted_inspection i
      WHERE i.account_key = a.account_key
        AND i.accepted_at_utc >= a.assigned_at_utc
        AND i.accepted_at_utc < a.assigned_at_utc + INTERVAL '7 days'
    ) AS activated
  FROM matured a
)
SELECT variant,
       COUNT(*) AS assigned_users,
       COUNT(*) FILTER (WHERE activated) AS activated_users,
       COUNT(*) FILTER (WHERE activated)::numeric
         / NULLIF(COUNT(*), 0) AS activation_rate
FROM per_account
GROUP BY variant;
~~~

**Lưu ý:** minh họa đúng logic window/denominator, chưa chứng minh backend events/assignments đầy đủ hoặc treatment assignments độc lập. `:as_of_utc` là placeholder cho parameter của query runner, không là SQL syntax native PostgreSQL nếu paste trực tiếp vào psql.

### 18.3. Vì sao dùng `EXISTS`?

Nếu user tạo 5 phiếu trong 7 ngày, join trực tiếp `assignments×inspections` rồi COUNT rows sẽ đếm user năm lần. `EXISTS` biến criterion thành Boolean per account, bảo đảm một user tối đa một activation. Cũng tránh multiplication khi kết hợp với transaction records.

### 18.4. Query retention D7

~~~sql
WITH matured AS (
  SELECT account_key, variant, assigned_at_utc
  FROM experiment_assignment
  WHERE experiment_id = 'EXP-ONB-42'
    AND eligible_at_assignment
    AND DATE_TRUNC('day', assigned_at_utc AT TIME ZONE 'UTC')
        + INTERVAL '8 days' <= (:as_of_utc AT TIME ZONE 'UTC')
),
per_account AS (
  SELECT a.variant, a.account_key,
         EXISTS (
           SELECT 1 FROM verified_activity e
           WHERE e.account_key = a.account_key
             AND (e.accepted_at_utc AT TIME ZONE 'UTC') >=
                 DATE_TRUNC('day', a.assigned_at_utc AT TIME ZONE 'UTC')
                   + INTERVAL '7 days'
             AND (e.accepted_at_utc AT TIME ZONE 'UTC') <
                 DATE_TRUNC('day', a.assigned_at_utc AT TIME ZONE 'UTC')
                   + INTERVAL '8 days'
         ) AS retained_d7
  FROM matured a
)
SELECT variant, COUNT(*) AS matured_users,
       COUNT(*) FILTER (WHERE retained_d7) AS retained_users,
       COUNT(*) FILTER (WHERE retained_d7)::numeric
         / NULLIF(COUNT(*), 0) AS d7_retention
FROM per_account GROUP BY variant;
~~~

Query này minh họa **calendar UTC day+7** của `accepted_at`, không phải rolling 7 days; cần thêm data arrival grace nếu bảng verified activity có thể ingest trễ. Trong môi trường thật timestamp should use consistent UTC convention và proper indexes.

### 18.5. Revenue ledger theo signed adjustments

Giả định mỗi transaction có các adjustment rows **đã xác minh**, mỗi row có canonical unique id và signed amount. Refund được gắn với **original purchase cohort timestamp** theo metric policy:

~~~sql
CREATE TABLE reconciled_revenue_adjustment (
  ledger_event_id TEXT PRIMARY KEY,
  account_key TEXT NOT NULL,
  purchase_origin_at_utc TIMESTAMPTZ NOT NULL,
  verified_at_utc TIMESTAMPTZ NOT NULL,
  signed_net_amount_vnd NUMERIC(20, 2) NOT NULL
);

-- +purchase amount, -refund/chargeback adjustment
-- giữ điều chỉnh theo cùng original purchase window.
~~~

Một khoản điều chỉnh đã được tính trong signed net amount **không** trừ lần nữa trong query tổng hợp. Đây là **quy ước tập luyện**, cần Finance xác nhận có phù hợp revenue recognition/fees/FX hay không.

### 18.6. Revenue ITT đã điều chỉnh đến ngày freeze

~~~sql
WITH matured AS (
  SELECT account_key, variant, assigned_at_utc
  FROM experiment_assignment
  WHERE experiment_id = 'EXP-ONB-42'
    AND eligible_at_assignment
    AND assigned_at_utc + INTERVAL '30 days' <= :as_of_utc
),
per_account AS (
  SELECT a.variant, a.account_key,
         COALESCE((
           SELECT SUM(x.signed_net_amount_vnd)
           FROM reconciled_revenue_adjustment x
           WHERE x.account_key = a.account_key
             AND x.purchase_origin_at_utc >= a.assigned_at_utc
             AND x.purchase_origin_at_utc <
                   a.assigned_at_utc + INTERVAL '30 days'
             AND x.verified_at_utc <= :reconciliation_freeze_at_utc
         ), 0) AS net_revenue_vnd
  FROM matured a
)
SELECT variant,
       COUNT(*) AS assigned_users,
       SUM(net_revenue_vnd) AS total_net_vnd,
       AVG(net_revenue_vnd) AS net_revenue_per_user_vnd
FROM per_account
GROUP BY variant;
~~~

Phải đặt `reconciliation_freeze_at_utc` bằng một cut-off có ý nghĩa cho cả groups. Nếu nhóm A trưởng thành 90 ngày còn B mới 30 ngày, refunds của A đã đến đầy đủ hơn; cần align age/freeze-age, không so mọi historical refunds bất đối xứng. Query không tự giải bài toán subscription revenue recognition, cross-device mapping hoặc late store transactions.

### 18.7. Attribution ở bảng QA riêng

~~~sql
-- Tín hiệu attribution được tổng hợp riêng; không join để định nghĩa ITT.
SELECT campaign_id, attribution_model, attribution_window,
       COUNT(*) AS postback_rows
FROM attribution_postback_staging
WHERE postback_received_at_utc >= :start_utc
  AND postback_received_at_utc < :end_utc
GROUP BY campaign_id, attribution_model, attribution_window;
~~~

`postback_rows` là **số dòng sau staging rules**, không mặc định là số unique installs/converted accounts. Với privacy/cohort aggregation cần quy tắc postback dedup và winning/nonwinning đúng provider.

### 18.8. Kiểm multiplicity khi join

~~~sql
SELECT experiment_id, account_key, COUNT(*) AS n
FROM experiment_assignment
GROUP BY experiment_id, account_key
HAVING COUNT(*) > 1;
~~~

Với primary key như demo, query không trả row. Trong data warehouse có thể không có constraint, kiểm unique/exact assignments, duplicate ledger IDs, matching identity coverage và join cardinality sau transform.

### 18.9. Audit kết quả

Lưu query version, inputs/snapshot paths có quyền, deployment/schema versions, data completeness, số eligible/excluded trước assignment, SRM test, mismatches và review sign-off. Query chạy xanh không chứng minh data từ store/API đã đối soát đủ.

## 19. Instrumentation Android: đo exposure và local action an toàn

### 19.1. Nguyên tắc

Client Android nên nhận **variant assignment ổn định từ server**, hiển thị UI theo effective config, ghi `EXPERIMENT_EXPOSED` khi UI thực render và lưu event offline bền nếu có chính sách/consent cho phép. Business conversion đi qua backend authoritative. **Không** để mỗi lần mở app tự random variant mới.

### 19.2. Event schema gợi ý

~~~kotlin
data class ExperimentEvent(
    val eventId: String,              // opaque random UUID
    val experimentId: String,         // EXP-ONB-42
    val variant: String,              // A or B
    val appVersionCode: Long,
    val eventName: String,            // exposed/local_saved/etc.
    val occurredAtEpochMillis: Long,  // untrusted device time
    val eventSchemaVersion: Int = 1
)
~~~

Không chứa email, ảnh, GPS, raw inspection payload, advertising ID hoặc token. `eventId` cần unique per event để dedup, không dùng identity user global. Assignment authority nằm ở server/service, không ở field client tự gửi.

### 19.3. Lưu event offline qua Room

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey

@Entity(tableName = "analytics_outbox")
data class AnalyticsOutboxRow(
    @PrimaryKey val eventId: String,
    val experimentId: String,
    val variant: String,
    val eventName: String,
    val occurredAtMillis: Long,
    val attempts: Int = 0
)

@Dao
interface AnalyticsOutboxDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun enqueue(row: AnalyticsOutboxRow): Long
}
~~~

Đây là fragment của Room, cần Database/DAO/app dispatch và migration thật. Event queue phải có consent/data minimization, retention/queue caps và có thể drop noncritical analytics khi quá tải **mà không ảnh hưởng business outbox**. Không đặt analytics outbox và business outbox trong một “clear cache” chung.

### 19.4. Event khi màn hình thật sự hiển thị

~~~kotlin
// Conceptual usage in a lifecycle-safe UI effect:
suspend fun recordExposureOnce(
    eventId: String,
    assignmentVariant: String,
    dao: AnalyticsOutboxDao
) {
    dao.enqueue(
        AnalyticsOutboxRow(
            eventId = eventId,
            experimentId = "EXP-ONB-42",
            variant = assignmentVariant,
            eventName = "onboarding_rendered",
            occurredAtMillis = System.currentTimeMillis()
        )
    )
}
~~~

`eventId` phải được tạo/persist theo **one exposure definition**, không tạo UUID mới mỗi Compose recomposition/Activity recreation rồi đếm exposure nhiều lần. Server vẫn dùng `assigned_at` cho ITT, exposure chỉ để đo delivery.

### 19.5. Background upload

WorkManager phù hợp work **deferrable** có constraints, không hứa event sync tức thì khi offline/Doze. Gửi theo bounded batches/retry backoff và idempotent event IDs; không gửi analytics trong foreground on every render làm giật UI. Nếu consent bị thu hồi, phải ngừng collection/handling theo policy, không bypass để có số đầy đủ.

### 19.6. Liên hệ billing

Play Billing purchase callbacks là tín hiệu transaction state, nhưng verified revenue nên đến từ **backend purchase verification + RTDN/Developer API** chứ không ghi `purchase_complete` từ một click để tính tiền. Không đưa purchaseToken thô vào analytics custom dimensions.

### 19.7. Android device QA

Kiểm API min/phổ biến/mới, low-memory, process death, reinstall, app update, account switch, locale, network offline/2G/reconnect, consent denied và invalid referral. Đảm bảo variant assignment stable, local action không mất, backend dedup và crash guardrails giữ được sample.

## 20. Instrumentation iOS: Swift, StoreKit và dữ liệu gửi trễ

### 20.1. Assignment trước UI

SwiftUI có thể redraw thường xuyên khi state thay; đừng ghi `exposed` mỗi `body` render. Dùng một coordinator/view model với assignment từ server, một stable exposure ID theo experiment/session rule và persist an toàn. Trên iOS nhiều scenes/iPad windows có thể hiển thị đồng thời, phải chống duplicate.

### 20.2. Schema Swift gợi ý

~~~swift
import Foundation

struct ExperimentEvent: Codable, Sendable {
    let eventID: UUID
    let experimentID: String
    let variant: String
    let appBuild: String
    let eventName: String
    let occurredAt: Date
    let schemaVersion: Int
}

func makeExposureEvent(variant: String) -> ExperimentEvent {
    let build = Bundle.main.object(
        forInfoDictionaryKey: "CFBundleVersion"
    ) as? String ?? "unknown"
    return ExperimentEvent(
        eventID: UUID(),
        experimentID: "EXP-ONB-42",
        variant: variant,
        appBuild: build,
        eventName: "onboarding_rendered",
        occurredAt: Date(),
        schemaVersion: 1
    )
}
~~~

Đoạn code minh họa **tạo event**, chưa bảo đảm “exposure once” hay storage bền. UUID được sinh mỗi lần gọi; production phải kiểm lifecycle/exposure key để tránh duplicate, persist qua Core Data/SwiftData nếu cần và tôn trọng consent.

### 20.3. Dữ liệu offline iOS

SwiftData/Core Data hoặc file-based queue có thể lưu event trước khi mạng trở lại; `BGTaskScheduler` chỉ chạy trong constraints OS, không đảm bảo chính xác giờ. Nếu analytics gửi trễ, đánh dấu event occurrence vs server receipt, dedup và queue caps. Business outbox có độ ưu tiên cao hơn analytics.

### 20.4. Multi-scene và account switch

U7 mở hai iPad windows cùng onboarding có thể tạo hai exposure events nếu view lặp; analytics pipeline dedup theo stable experiment+account exposure key. Khi U7 logout/U8 login, cancel late callbacks và đổi scope; **không** gán U7 revenue/retention cho U8 do stale Swift concurrency task.

### 20.5. StoreKit 2 transaction handling

StoreKit 2 transaction updates, verified transactions và App Store Server Notifications có thể đến nhiều lần/khác thứ tự. Backend cần idempotent reconciliation, pending/refund/revocation handling, entitlement checks, signed JWS verification. **Client success UI không thay store-verified revenue**; TestFlight/sandbox không được trộn vào real revenue.

### 20.6. iOS attribution privacy

AdAttributionKit postbacks aggregated/thresholded không cho phép tự gán user-level revenue qua IDFA/hashed email khi không có quyền. Giữ ad campaign outcomes ở báo cáo attribution; causal experiment random theo account/business objective riêng, hoặc valid geo/holdout design phù hợp quảng cáo.

### 20.7. iOS QA

Test iPhone/iPad, fresh install/app update, airplane mode, process termination, permission denied, multiple scenes, purchase pending/refunded, StoreKit sandbox, app version/build strings, D7 UTC day boundaries và delayed server ingest. Chỉ báo PASS sau khi chạy với synthetic fixture, không dựa Swift code snippet.

## 21. Vận hành experiment: preflight, chạy, dừng, phân tích và rollout

### 21.1. Hai release khác nhau cần quản lý

**App binary release** chứa code onboarding A/B, SDK và analytics schema; **experiment configuration release** quyết định ai nhận B, khi nào và điều kiện nào. Một thiết bị có binary 1.9.0 nhưng vẫn thấy A vì flag chưa fetch/activate. Đừng trộn store rollout tỷ lệ 10% với experiment assignment 50:50 trong tập đã eligible.

### 21.2. Tính đủ điều kiện theo phiên bản

Nếu B cần code chỉ có ở Android versionCode 1900/iOS build 19003, người dùng bản cũ không phải eligible treatment. Nếu app store rollout đang thay tỷ lệ hàng ngày, population thay theo thời gian; pre-register design hoặc giữ rollout stable trước khi inference, không tự random cả client không thể render B.

### 21.3. Preflight kiểm chéo Android/iOS

~~~text
Experiment ID, hypothesis, owner and target decision defined.
Assignment unit stable across iOS/Android and app reinstall.
Server-side ledger and treatment configuration audited.
Correct eligible builds, OSs, locale and accounts checked.
Primary metric contract and reporting dates frozen.
Revenue reconciler supports payments/refunds/voids.
Data retention/privacy/consent/SDK collection approved.
Offline event outbox safe and idempotent.
SRM, sample-size/power and guardrail triggers preplanned.
Feature rollback and app store incident procedures documented.
~~~

### 21.4. A/A test

Trước A/B, chia hai nhóm cùng **một UX** để kiểm randomization, event schema, SRM, rate stability, account joins và revenue reconciliation. A/A không chứng minh mọi confounder được loại bỏ, nhưng giúp bắt lỗi phân phối/hệ thống đo lường khi không có treatment thật.

### 21.5. Ramp-up có guardrails

Bắt đầu với traffic nhỏ để bảo đảm startup, offline save, billing và auth không regress; tăng theo gate đã định. Tránh đổi variant allocation, app binary, backend pricing hoặc attribution mapping cùng lúc mà không ghi ledger — mọi thay đổi có thể phá tính nhất quán cohorts.

### 21.6. Thời điểm freeze experiment

Thử nghiệm có thể ngừng cấp assignment mới hôm D14, nhưng phải chờ users đã assigned hoàn thành **D7/30-day windows**, các ingestion grace và revenue adjustment cut-offs. Không kết luận retention 30 ngày vào ngày kết thúc traffic nếu cohort mới chỉ có 2 ngày quan sát.

### 21.7. Chạy fixed-horizon hay sequential?

Nếu team chọn fixed horizon thì không điều chỉnh stopping theo p-value từng ngày. Nếu cần dừng khi đủ evidence, dùng validated sequential method có rule trước; safety stop luôn ưu tiên nếu ảnh hưởng dữ liệu/security và phải ghi hậu quả đến estimation.

### 21.8. Change ledger

| Change | Cần ghi | Vì sao |
| --- | --- | --- |
| Mobile build | App ID, code/build, git SHA, SDK graph | Biết code nào chạy |
| Experiment config | Revision, assignment policy, start/end | Biết exposure |
| Analytics SDK | Version, sampling, consent behavior | Phát hiện measurement drift |
| Backend | Deployment/API contract | Phát hiện server conversion changes |
| Store Billing | Verification/reconciliation policy | Tính revenue |
| Attribution provider | Model, lookback, campaign mapping | Diễn giải reported installs |
| Metric contract | Version, window, denominator | Tránh đổi definitions |

### 21.9. Nếu phải rollback giữa thử nghiệm

Không làm “B→A” trong cùng analysis rồi vẫn coi user B có treatment ổn định nếu họ đổi UX giữa window. Quyết định strategy: ITT theo initial assignment, treatment exposure logs để sensitivity, đánh **experiment interrupted** khi cần, lưu thay đổi/giới hạn và cân nhắc rerun.

### 21.10. Handover

Product, Mobile, Data, Backend, Finance/Payments, Privacy, Experimentation và Support cần biết owners, dashboard links, cut-offs, sample/guardrails, current status và backout. Không chia sẻ credentials/transaction tokens trong document marketing.

## 22. Data quality, reconciliation tests và điều kiện vô hiệu thí nghiệm

### 22.1. Ba cấp độ kiểm

1. **Schema/source**: event fields đúng types, version, timestamps, value limits.
2. **Identity/ledger**: assignment uniqueness, idempotent business operation, verified transaction and refund handling.
3. **Causal readiness**: randomization balance, eligible population, maturity, missingness, no post-treatment filtering.

Một query không lỗi SQL chỉ chứng minh **syntax/logic có thể chạy**, không chứng minh randomization hoặc finance data đúng.

### 22.2. Reconciliation coverage

Đo `verified_server_operations / client_reported_success` theo matching ID/period và cả `server_only`, `client_only`, `duplicate`. Nếu B có thêm offline events chưa sync, coverage có thể khác A; báo discrepancy theo variant/platform, không loại nhóm missing khỏi numerator mà không điều chỉnh.

### 22.3. Sample-ratio mismatch

50:50 assignment mà warehouse xuất 40:60 là red flag. Kiểm raw assignment ledger **trước** analytics joins, SDK init/crashes, OS eligibility và dedup; nếu ledger 50:50 mà dashboard 40:60, lỗi thường ở collection/filter. Cần audit chứ không “normalize” counts về 50:50 để che.

### 22.4. Duplicate-account risk

Nếu mỗi user tạo nhiều accounts để lấy referral reward hoặc app reinstall tạo anonymous identity mới, treatment counts bị inflate. Anti-fraud/identity stitching phải tuân privacy/law; không dùng aggressive fingerprinting làm giải pháp tự động. Ghi bot/test account filters pre-treatment.

### 22.5. Refund coverage

Nếu Google Play RTDN bị trễ/không nhận nhưng Developer API đã có refund, bảng revenue phải reconcile/backfill. Nếu App Store history có transaction refunded/revoked và purchase_success analytics vẫn còn, store-authoritative state cập nhật ledger. Chi phí và finance policy phải dùng snapshot cùng thời kỳ.

### 22.6. Time-zone drift

Thay một pipeline từ UTC sang user-local calendar khiến D7 cohorts và midnight purchases đổi; phải version metric definition, dual-run và annotate. Trước khi coi retention tăng 1,5pp, kiểm thay đổi timezone logic giữa variants hoặc app versions.

### 22.7. Event taxonomy consistency

Nếu A gửi `first_inspection_accepted` sau server ACK còn B gửi event ngay lúc tap Save, conversion B sẽ tăng giả. Cùng một metric cần **cùng backend canonical success semantics** cho cả A/B, không cho mỗi variant định nghĩa success khác.

### 22.8. Canary/health checks của pipeline

Theo dõi out-of-order events, late-data percent, server-only/client-only rates, currency conversion gaps, missing transaction IDs, unknown attribution values, duplicate operation IDs, negative net revenue and zero denominators. Một pipeline trả 0 attributed installs sau privacy threshold change không được khiến hệ thống tự kết luận campaign tệ.

### 22.9. Khi nào invalidate/rerun?

**Invalid experiment** khi assignment bị phá nghiêm trọng, control/treatment nhận nội dung lẫn, measurement contracts khác nhau, revenue mapping mất có hệ thống, eligibility thay theo treatment mà analysis không xử lý, hoặc security/data loss buộc dừng. **Inconclusive** khi effect CI rộng, guardrail coverage thấp hoặc cohort chưa đủ trưởng thành. **Negative result** khi thiết kế hợp lệ và effect không đạt tiêu chí — không gọi mọi negative là lỗi đo lường.

### 22.10. Kết quả QA phải đi kèm evidence

| Kiểm tra | Bằng chứng |
| --- | --- |
| Unique assignments | PK audit + sampled replay |
| Equal allocation | SRM test on raw ledger |
| Event semantics | Client vs server accepted test |
| Revenue verified | Store/PSP transaction samples + refunds |
| Offline completeness | Delayed sync fixture, watermarks |
| Retention correctness | UTC day boundaries, mature cohort |
| SDK/privacy consistency | Consent/collection/version inventory |
| No unsafe loss | 1.000 rows/200 pending integrity |

## 23. Quyền riêng tư, consent và ranh giới không được vượt

### 23.1. Attribution không cho phép giám sát toàn bộ cá nhân

Apple AdAttributionKit, SKAdNetwork và Android Install Referrer đều có điều kiện/giới hạn; chúng **không cho phép** nối mã quảng cáo của mọi người dùng với email, precise GPS, ảnh hoặc tiền sử mua hàng nếu không có cơ sở/consent. Phân tích tăng trưởng tốt có thể làm ở cấp aggregate/experiment cohorts mà không lộ PII.

### 23.2. Phân biệt ID

| ID | Mục đích | Không làm |
| --- | --- | --- |
| Account key nội bộ | Identity/entitlement/experiment unit | Public analytics dimension |
| Ephemeral event ID | Dedupe client events | Cross-app fingerprint |
| Store transaction token/ID | Backend verification | Marketing CSV công khai |
| Ad network campaign ID | Attribution diagnostics | Auth authority |
| IDFA/AAID | Chỉ theo policy/consent áp dụng | Assume universally available |
| Aggregated cohort ID | Reporting | Re-identify small group |

### 23.3. Measurement dưới privacy thresholds

Null/suppressed AdAttributionKit conversion values là cơ chế bảo vệ, không phải lỗi cần “khắc phục” bằng fingerprinting. Nhóm nhỏ có thể phải suppress/aggregate report, không hiển thị từng user. Với randomized experiments, dùng first-party authorized account outcome trên backend khi phù hợp và publish aggregate effects.

### 23.4. ATT và Android privacy

iOS ATT phải đánh giá theo định nghĩa tracking của Apple; trên Android xem Play Data safety, Advertising ID/SDK requirements và chính sách/luật hiện hành. Không dùng “chỉ phục vụ A/B” như lý do bỏ qua consent. Với crash/analytics SDK bên thứ ba phải review data flows, retention, sharing và opt-out.

### 23.5. Consent có thể khác giữa variants

Nếu B prompt privacy/permission khác A, tỷ lệ measurement missing cũng có thể khác; điều đó tự nó là outcome UX/consent cần báo. **Không** loại users opt-out khỏi B nhưng giữ opt-out trong denominator A; thực hiện analysis theo first-party lawful outcomes và độ phủ đúng.

### 23.6. Không cần raw ảnh/vị trí để đo activation

Để biết server đã chấp nhận phiếu đầu tiên, chỉ cần canonical `accepted` state, thời gian và pseudonymous assignment mapping; không phải copy phiếu có serial number, GPS và ảnh sang analytics warehouse. Nếu cần audit chi tiết, dùng authorized backend lookup/bảo mật, hạn chế lifetime, không đưa payload vào BI.

### 23.7. Cross-account contamination là hard failure

U7 logout, U8 login, asynchronous event từ U7 tới muộn phải giữ assignment/identity scope của U7 hoặc bị drop theo policy, **không** chèn vào U8 revenue/conversion. Backend entitlement và record authorization không được dựa client variant string.

### 23.8. Định kỳ audit SDK

Nâng Firebase/analytics/MMP/payment SDK có thể thay data fields/collection defaults. Mỗi release cần inventory data collection, SDK versions, Apple Privacy Manifest/Store App Privacy, Play Data safety và việc xóa dữ liệu theo consent. **Không** bật log nhạy cảm cho production chỉ vì experiment sample chưa đủ.

### 23.9. Access and retention

Finance có quyền đối soát transaction details, Product xem aggregate metrics, Mobile QA xem synthetic event traces, Security quản incident-sensitive evidence. API keys/store credentials ở vault, row-level permissions, retention/audit phù hợp. Không xuất raw transaction/account mapping qua chat để làm slide marketing.

## 24. Decision memo: khi nào Ship, Hold, Rerun hoặc Rollback?

### 24.1. Không để một nút “Winner” quyết định

Một công cụ A/B có thể chọn variant dẫn đầu theo primary goal, nhưng team cần xem **sample integrity, conversion effect, revenue reconciliation, retention, costs, hard guardrails, uncertainty và rollout feasibility**. “Winner” là thông tin thống kê có điều kiện, không phải phê duyệt sản phẩm/bảo mật/kế toán.

### 24.2. Bốn quyết định

| Quyết định | Điều kiện điển hình |
| --- | --- |
| **Ship** | Design valid, business effect vượt hurdle, guardrails pass |
| **Hold** | Thiếu finance reconciliation, cohort chưa mature, CI rộng |
| **Rerun** | SRM/measurement contamination hoặc giả thuyết mới |
| **Rollback/Stop** | Data loss, security issue, severe UX/stability regression |

### 24.3. Case chính đang nghiêng về đâu?

Activation +3pp, CI minh họa +1,86..+4,14pp, D7 +1,5pp, net revenue +30m VND trước incremental cost, extra cost +50m → **contribution −20m** theo point estimates. Hơn nữa chưa có revenue variance/CI; attribution tăng 45,71% không làm thay điểm kinh tế. Theo tiêu chí ưu tiên net contribution, **không nên rollout toàn bộ chỉ dựa các số này**. Có thể Hold/Refine nếu một phiên bản tiết kiệm chi phí vẫn tăng activation.

### 24.4. Báo rõ các đại lượng

~~~text
Experiment: EXP-ONB-42 (synthetic)
Randomized units: 10k A / 10k B
Primary: verified activation 7d
  A=20%, B=23%, delta=+3pp, relative=+15%
  Approx 95% CI delta: +1.86pp to +4.14pp (assumptions apply)
Retention D7: 30% vs 31.5%, delta=+1.5pp
Net revenue 30d: 400m vs 430m VND, per-user +3,000 VND
Revenue uncertainty: UNKNOWN without per-user distribution
Incremental cost: 50m VND
Estimated incremental contribution: -20m VND
Partner attributed installs: 3,500 vs 5,100 (+45.71%)
Attribution is credit, not incremental installs
Hard guardrails: NOT_RUN unless QA evidence exists
Decision: HOLD / REFINE, subject to business objectives
~~~

### 24.5. Không tối ưu chỉ một KPI

Nếu experiment có primary activation tăng rõ nhưng retention giảm hoặc refunds tăng, có thể là onboarding dẫn user thực hiện một hành động sớm rồi hối tiếc. Mục tiêu nên là **giá trị bền vững** với trải nghiệm tin cậy, không gây phiền bởi push/paywall/tracking.

### 24.6. Sensitivity analyses

Thử theo Android/iOS, region, new vs returning accounts, offline-heavy vs online, 7d/30d (đã pre-register), after-refund revenue cut-off và alternative verified-occurrence metric. Ghi exploratory vs confirmatory, tránh chỉ chọn subgroup tốt nhất rồi báo tổng.

### 24.7. Report những gì chưa biết

Những thứ unknown: amount of delayed refunds, late offline actions, OS coverage, consent missingness, long-term LTV, variance của revenue, count of cached/offline users. Viết “pending verification” thay vì bịa số hoặc đưa expected values thành actual.

### 24.8. Stop rule trước tăng rollout

Quyết định Ship có thể đặt điều kiện: no lost drafts/account leaks, verified stable iOS/Android device tests, positive/acceptable expected incremental margin với downside constraints, maturity đầy đủ và support ready. Nếu một hard guardrail fail, **tạm dừng** bất kể relative activation uplift.

### 24.9. Giải thích kết quả cho lãnh đạo

“Bản onboarding mới giúp thêm khoảng 300 verified activations trên 10.000 users theo điểm ước lượng, nhưng chi phí phát sinh 50m lớn hơn incremental net revenue 30m trong 30 ngày; attributed installs báo tăng 1.600 không chứng minh 1.600 users tăng thêm” là thông điệp chính xác hơn một slide “+46% growth”.

### 24.10. Báo cáo có lineage

Decision memo cần link tới experiment preregistration, assignment ledger snapshot, metric SQL version, store/finance reconciliation, platform-specific analyses, QA/guardrails, ownership, approvals và time-zone/cutoff. Một screenshot attributed ROAS không đủ cho quyết định sản phẩm.

## 25. Mười hai tình huống đánh giá thử nghiệm mobile

### 25.1. Case A — Attributed installs tăng nhưng accounts không tăng

**Given:** Đơn vị mạng quảng cáo báo attributed installs tăng từ 3.500 lên 5.100 giữa hai giai đoạn, nhưng backend verified new accounts không đổi, retention D7 và net revenue/user tương đương. **Suy luận sai:** “Chiến dịch tạo thêm 1.600 người dùng”. **Khả năng:** attribution window/model, credit reallocation từ organic, reinstall hoặc fraud. **Hành động:** đối chiếu campaign IDs, install vs redownload, postback privacy, total account acquisition, có holdout để ước lượng incrementality; không tăng ngân sách chỉ theo credits.

### 25.2. Case B — Conversion click tăng nhưng backend accepted giảm

**Given:** Variant B cho nút “Lưu” lớn hơn; `save_button_clicked` tăng 30%, nhưng server `inspection_accepted` giảm do request validation fail. **Suy luận sai:** “Activation tăng 30%”. **Hành động:** dùng canonical accepted-operation metric làm primary, debug 4xx theo build/OS, offline queue và authZ; tạm dừng rollout khi mất dữ liệu hoặc không thể hoàn thành nghiệp vụ.

### 25.3. Case C — Trial sign-ups nhiều, refunds cũng nhiều

**Given:** B làm nhiều users bắt đầu subscription trial, purchase_started tăng 50%, nhưng verified paid conversions không đổi và refunds tăng. **Suy luận sai:** “Doanh thu của B tăng 50%”. **Hành động:** đối soát StoreKit/Play transaction states, trial-to-paid, refunds/revocations theo cohort 30/90d, net revenue per assigned account và consumer trust/retention. Không lấy trial entitlement làm cash.

### 25.4. Case D — Server nhận trễ phiếu được lưu offline

**Given:** User assigned B lưu local draft ngày thứ 6 nhưng backend nhận ngày 9 do mất mạng. **Suy luận sai:** “App bị lỗi nên user không activation ở ngày 6” hoặc “Cứ dùng client time là đủ”. **Hành động:** theo `server_activation_7d_v1` không tính server-accepted day9; báo riêng verified local occurrence với bounded grace/clock safeguards và offline sync completion. Kiểm treatment có thay network behavior không.

### 25.5. Case E — SRM sau khi rollout feature

**Given:** Phân bổ 50:50 trên server nhưng analytic event export thấy 8.000 A/12.000 B. Bên B dùng Android library mới gây crash trước khi Analytics SDK init. **Suy luận sai:** “B thực sự có nhiều users hơn nên winner”. **Hành động:** xem raw server assignment ledger, SDK initialization, crash/Play vitals, consent & event missingness; giữ ITT assignment base, có thể invalidate/rerun nếu metric missingness không khắc phục đáng tin.

### 25.6. Case F — App reinstall làm tăng installs

**Given:** Một người dùng cài lại Android ba lần và Play Install Referrer được đọc sau mỗi install; partner ghi ba installs nhưng account chính vẫn một. **Suy luận sai:** “Ba khách hàng mới”. **Hành động:** phân biệt installs, re-installs, first opens, verified new accounts; dùng identity mapping có quyền và không fingerprinting; referral incentives dựa backend eligibility.

### 25.7. Case G — iOS postback thiếu conversion value

**Given:** AdAttributionKit report trả một số postbacks có conversion value null/suppressed ở nhóm nhỏ. **Suy luận sai:** “Null = user mua 0 VND” hoặc “Apple mất đơn hàng”. **Hành động:** giữ unknown theo privacy tier, kiểm aggregation/coverage/timing, dùng store-verified revenue ở tầng aggregate riêng; không dùng IDFA/hashed identifiers trái consent để tái nhận dạng.

### 25.8. Case H — D7 cao nhưng D30 giảm

**Given:** B gửi nhiều push nhắc phiếu, D7 retained users tăng 2pp nhưng D30 giảm 5pp, notification opt-outs tăng. **Suy luận sai:** “B chắc chắn tốt vì D7 thắng”. **Hành động:** retention windows/pre-registered guardrails, opt-out, app uninstall, notification policy và qualitative feedback; xét Stop/Refine, không ép user bật push.

### 25.9. Case I — Revenue gross tăng nhưng net giảm

**Given:** B có gross billings 500m, A có 440m, nhưng B refunds/reversals 120m, A 30m. **Tính:** B net 380m, A net 410m (giả định chỉ adjustments đó), treatment net **−30m**. **Suy luận sai:** “B tăng doanh thu +60m”. **Hành động:** đối soát transactions/settlements và ghi refunds/chargebacks đúng as-of; không quyết định từ gross purchase events.

### 25.10. Case J — Join revenue với events nhân đôi

**Given:** Một account có 4 app_open events và 2 store transactions. Query join assignment × events × transactions tạo 8 rows, rồi SUM transaction amounts bị nhân bốn. **Suy luận sai:** “B có doanh thu gấp 4”. **Hành động:** pre-aggregate distinct ledger events theo account trước khi join, kiểm unique transaction/adjustment IDs và reconciliation audit.

### 25.11. Case K — Variant phụ thuộc OS và SDK

**Given:** B có hiệu quả tốt ở iOS nhưng Android API 26 crash trước onboarding; chỉ users Android survived mới gửi event. **Suy luận sai:** “Conversion B tốt ở cả hai nền tảng vì dashboard overall +15%”. **Hành động:** stratify by platform/OS/build, đối chiếu server assignment ledger và system crash signals, kiểm sample-selection bias/hard guardrails. Đừng bật B cho toàn bộ OS khi chưa sửa crash.

### 25.12. Case L — Tăng activation nhưng contribution âm

**Given:** Case xuyên suốt: activation 20→23%, net revenue 400→430m VND nhưng additional cost 50m VND; attributed installs 3.500→5.100. **Kết luận:** primary point estimate positive, contribution **−20m VND** trước uncertainty, attribution chỉ credit. **Hành động:** Hold/Refine hoặc nhắm cohort chi phí thấp với phân tích pre-registered; kiểm revenue variance, D30/90, refunds/retention và tất cả hard guardrails trước quyết định.

### Lưu ý chung cho 12 tình huống

Chúng là **ca độc lập**: Case I có số 440/500m **không** được cộng với 400/430m của case xuyên suốt; Case H cũng có retention giả định riêng. Với một case thiếu dữ kiện, hãy ghi **khả năng và kiểm chứng cần làm**, không bịa causal certainty.

## 26. Ma trận 80 ca nghiệm thu experiment impact và reconciliation

**GA-01 đến GA-80** là **đặc tả kiểm thử và điều kiện kiểm toán**, không phải 80 tests đã chạy. Đối với thực thi thật, mỗi ca cần `experiment_id, variant, assignment unit, platform/build/SDK, source/metric version, SQL revision, dataset snapshot/as-of, consent/policy, steps, expected/actual, owner, evidence và PASS/FAIL/BLOCKED/NOT_RUN`. Một file code hoặc dashboard mẫu không chứng minh ca đã PASS.

### 26.1. Assignment, identity và event schema (GA-01 đến GA-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-01 | Server phân bổ account A/B | Một account có một variant ổn định |
| GA-02 | Reinstall Android với account cũ | Không thành random unit mới |
| GA-03 | U7 dùng Android và iPad | Một assignment theo account |
| GA-04 | U7 logout, U8 login | Context không gán events chéo |
| GA-05 | Hai Compose recompositions | Không tạo hai exposure cho cùng display |
| GA-06 | SwiftUI two scenes | Exposure dedup theo policy |
| GA-07 | Client cố gửi variant khác server | Server ledger vẫn authoritative |
| GA-08 | SDK event thiếu schemaVersion | Event quarantine/version handling |
| GA-09 | Legacy app không log active flag | Value=unknown, không ép off |
| GA-10 | Duplicate eventId trong offline queue | Upsert ignore/dedup chính xác |
| GA-11 | Experiment assignment đổi khi relaunch | Integrity check chặn |
| GA-12 | Client logs chứa raw account email | Privacy gate chặn |

### 26.2. Randomization, eligibility, exposure và causal validity (GA-13 đến GA-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-13 | Allocation preplanned 50:50 | SRM test trên raw assignments |
| GA-14 | Dashboard A=8k/B=12k | Điều tra missingness trước effect |
| GA-15 | Treatment chỉ chạy build 1900 | Eligibility dựa build trước treatment |
| GA-16 | User không thấy UI B do config offline | ITT giữ assignment |
| GA-17 | Flag B activate muộn ngày 2 | Exposure có timestamp riêng |
| GA-18 | Analysis lọc users bấm B | Báo per-protocol là biased |
| GA-19 | Team members ảnh hưởng nhau | Cluster/interference được xét |
| GA-20 | Early adopter OS khác control | Covariate/cohort balance QA |
| GA-21 | A/A test có conversion giả khác | Pipeline/randomization issue được phát hiện |
| GA-22 | Peeking fixed-horizon hàng giờ | Không dừng tùy p-value |
| GA-23 | Hơn 20 exploratory segments | Multiple testing/claim limits |
| GA-24 | Referrer recorded sau assignment | Không suy treatment tạo click trước đó |

### 26.3. Attribution và media reporting (GA-25 đến GA-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-25 | AdAttributionKit postback về muộn | Ghi attribution event vs receipt time |
| GA-26 | Conversion value bị null/suppressed | Unknown, không coi zero |
| GA-27 | Winning/nonwinning postbacks | Không cộng như independent installs |
| GA-28 | iOS redownload/reengagement | Không mặc định new unique user |
| GA-29 | iOS user từ chối tracking consent | Không fingerprint/ghép PII |
| GA-30 | Android Play Referrer unavailable | Unknown/source fallback hợp lệ |
| GA-31 | Install Referrer sau reinstall | Không tăng verified unique accounts |
| GA-32 | Referral string chứa token/PII | Safe parsing/redaction |
| GA-33 | Paid attributed installs tăng | Kiểm verified new accounts/holdout |
| GA-34 | Hai MMP đều claim một install | Rule/duplication không double count |
| GA-35 | Campaign ID rename | Dùng stable ID + mapping history |
| GA-36 | Last-click ROAS tăng, holdout flat | Không gọi incremental ROAS thắng |

### 26.4. Conversion, retention, cohorts và thống kê (GA-37 đến GA-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-37 | A 2.000/10k, B 2.300/10k | 20→23%, +3pp và +15% relative |
| GA-38 | User tạo 3 inspections | Một verified activation per account |
| GA-39 | Client click Save không backend ACK | Không tính activation |
| GA-40 | Reconnect accepted vào ngày D9 | Ngoài strict 7d server window |
| GA-41 | Event time D6 nhưng ingest D9 | Sensitivity metric/grace tách rõ |
| GA-42 | D7 cohorts chưa trưởng thành | Không tính 0 retention |
| GA-43 | Exact D7 vs rolling 7d | Metric IDs/definitions khác |
| GA-44 | U7 active trên Android+iOS D7 | Một retained account |
| GA-45 | D7 A=3000/B=3150 trên 10k | 30→31,5%, +1,5pp |
| GA-46 | Conversion CI tính sai bằng % relative | CI theo absolute pp đúng |
| GA-47 | Randomization theo 50 orgs | Cluster-robust inference |
| GA-48 | 30 cohorts, 10 metrics posthoc | Claims exploratory/multiple test |

### 26.5. Transactions, revenue và economics (GA-49 đến GA-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-49 | Client purchase button clicked | Không booked revenue |
| GA-50 | Store purchase state=PENDING | Không accepted net revenue |
| GA-51 | Play RTDN chỉ báo state changed | Query Developer API/backend verification |
| GA-52 | App Store transaction refunded | Signed adjustment/entitlement đúng |
| GA-53 | Subscription trial active | Không gọi realized cash |
| GA-54 | Store transaction + RTDN + API history | Một canonical transaction/lineage |
| GA-55 | A 400m/10k và B 430m/10k | 40k vs 43k VND ARPU |
| GA-56 | Net revenue +30m, cost +50m | Incremental contribution −20m VND |
| GA-57 | Gross tăng nhưng refunds mạnh | Decision dùng reconciled net |
| GA-58 | Warehouse join events × purchases | Không nhân doanh thu |
| GA-59 | Late refund vào T+45 | Freeze/restatement policy đối xứng |
| GA-60 | USD và VND trong cùng cohort | FX/minor units/taxes nhất quán |

### 26.6. Offline, SDK, security và dữ liệu thiếu (GA-61 đến GA-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-61 | Android Room analytics queue offline | Bền, dedup, consent đúng |
| GA-62 | iOS SwiftData data late sync | Event/receipt timestamps và policy |
| GA-63 | U7 có 1.000 rows, 200 pending | Update A→B không mất pending |
| GA-64 | INSP-0204 rev7/120 kPa | Dữ liệu không đổi ngoài ý muốn |
| GA-65 | Client đồng bộ retry 5 lần | Một operation, idempotent |
| GA-66 | Device clock lệch ngày D7 | Clock-skew guard/sensitivity |
| GA-67 | Analytics SDK init crash trước event | Denominator missingness flagged |
| GA-68 | Android vitals vs Crashlytics khác rates | Provider coverage/definitions rõ |
| GA-69 | iOS MetricKit window nhiều builds | Không gán hết latest |
| GA-70 | Variant thu consent khác nhau | Missingness và UX guardrail xét |
| GA-71 | Login U8 nhận callback U7 | Security hard No-Go |
| GA-72 | Event chứa GPS/ảnh/token | Data privacy gate fail |

### 26.7. Vận hành và quyết định (GA-73 đến GA-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| GA-73 | Thêm app build/SDK giữa experiment | Change ledger/caveat cập nhật |
| GA-74 | Remote flag rollback giữa cohort | ITT/interrupted exposure rõ |
| GA-75 | Guardrail mất dữ liệu fail | Stop không chờ p-value |
| GA-76 | Experiment có positive conversion but negative margin | Không auto Ship |
| GA-77 | Revenue thiếu per-user variance | Không bịa CI/significance |
| GA-78 | Finance snapshot chưa đối soát refunds | Decision=Hold/Provisional |
| GA-79 | Report chỉ trưng attributed installs | Rejected as causal evidence |
| GA-80 | Handover experiment | Metric SQL/source/owner/QA/decision ACK |

### 26.8. Mẫu ca kiểm thử có thể thực hiện

~~~text
ID: GA-55-RECONCILED-REVENUE-ITT
Experiment: EXP-ONB-42
Units: 10,000 control + 10,000 treatment synthetic accounts
Client: Android build 1900 / iOS build 19003 (record actual test build)
Assignment: stable server ledger; 1 account => 1 variant
Given:
  Use a synthetic store sandbox / fake PSP ledger.
  Include valid purchases, retries, pending, refunds, revocations.
  Have a separate attribution postback stream with missing values.
When:
  Execute canonical reconciliation and account-grain aggregation.
Then:
  A net revenue = VND 400,000,000 after matching adjustments.
  B net revenue = VND 430,000,000 after matching adjustments.
  All 20,000 assigned accounts remain in ITT denominator.
  Net revenue/user = VND 40,000 and 43,000 respectively.
  Attributed installs do not inflate revenue or user counts.
  Incremental costs +VND 50m yield contribution −VND 20m.
Evidence:
  Source versions, snapshots, transaction duplicate/refund tests,
  Finance definition, SQL hash, account coverage and owners.
Status: NOT_RUN until executed against authorized synthetic fixtures.
~~~

### 26.9. Thứ tự nghiệm thu

**Nguồn dữ liệu và randomization trước, hiệu quả thống kê sau.** Nếu GA-13/SRM không đạt, GA-58 nhân đôi revenue, GA-71 rò U7→U8 hoặc GA-63 mất 200 pending thì chưa có căn cứ Ship, bất kể GA-37 conversion trông đẹp. Các ca QA dựa synthetic environment không thay chứng cứ store/production khi bắt đầu rollout thật.

## 27. Checklist nghiệm thu một thử nghiệm tăng trưởng mobile

### 27.1. Câu hỏi và giả thuyết

- [ ] Tác động muốn đo được xác định bằng **counterfactual**, không chỉ attribution report.
- [ ] Experiment ID, chủ sở hữu, target population và hypothesis có thể kiểm sai.
- [ ] Unit randomization đúng account/workspace và tính interference được xem xét.
- [ ] Eligibility dựa pre-treatment signals, không filter post-treatment.
- [ ] Allocation ratio, timing, ramp-up, exposure rules được pre-register.
- [ ] A/A test/randomization sanity check có evidence.
- [ ] MDE/power/sample size/cluster assumptions được ghi.
- [ ] Fixed-horizon hoặc valid sequential stopping rule rõ.
- [ ] Metrics primary/secondary/guardrail và decision criteria được khóa trước.

### 27.2. Instrumentation trên Android/iOS

- [ ] Release app ID/Bundle ID, versionCode/build, SDK graph đã ghi.
- [ ] Assignment stable sau reinstall, multi-device và account switch.
- [ ] Exposure ghi lúc UI render thực, không mỗi recomposition.
- [ ] Android Room/WorkManager và iOS persistence/background queue xử lý offline.
- [ ] Event ID/operation ID bền và idempotent qua retry.
- [ ] Occurred/received/accepted timestamps và UTC window được phân biệt.
- [ ] Consent/opt-out, SDK init failure và missing data được đánh giá.
- [ ] Crash/ANR, memory, network/permission/device compatibility guards chạy.
- [ ] Không log tokens, raw GPS, ảnh, email hoặc purchase identifiers vào analytics.
- [ ] Test in-place update không mất 1.000 rows/200 pending của U7.

### 27.3. Attribution và acquisition

- [ ] Mọi bảng ghi rõ attributed, observed hay incremental.
- [ ] MMP/AdAttributionKit/SKAdNetwork/Play Referrer data sources và windows documented.
- [ ] Winning/nonwinning, redownload/reinstall, privacy-null và lag được xử lý.
- [ ] Campaign names vs stable IDs có mapping history.
- [ ] Có dedup hoặc giải thích overlap giữa các networks.
- [ ] Install counts không bị cộng vào account signups/conversions.
- [ ] Không dùng attributed ROAS làm incremental ROAS nếu chưa có causal estimate.
- [ ] Không dùng fingerprinting/IDFA/AAID trái privacy/consent.
- [ ] Ad holdout/geo experiment có validity review nếu đo campaign incrementality.

### 27.4. Conversion và retention

- [ ] Numerator/denominator cùng randomized unit.
- [ ] Verified activation là server accepted business operation theo contract.
- [ ] Duplicate attempts/operations không nhân count.
- [ ] Primary window origin là `assigned_at_utc` hoặc giá trị pre-registered khác.
- [ ] D7 exact-day khác rolling-seven-day có metric IDs riêng.
- [ ] Cohorts trưởng thành đủ trước analysis, có late-data policy.
- [ ] Offline occurrence vs server accepted được báo riêng.
- [ ] D1/D7/D30 và product activity vs app-open retention không trộn.
- [ ] ITT là primary; exposed/per-protocol analysis được ghi là phụ.
- [ ] SRM, balance, sample/CI/uncertainty được kiểm.

### 27.5. Doanh thu và tài chính

- [ ] Gross, net recognized, net proceeds và margin được định nghĩa rõ.
- [ ] Purchases verified bằng StoreKit/App Store Server/Play Backend/API hoặc PSP tương ứng.
- [ ] Pending, renewal, trial, refund, void/revoke, subscription upgrade được xử lý.
- [ ] Transaction IDs/adjustment rows được dedup trước account join.
- [ ] Không nhân revenue khi join events với purchases.
- [ ] Currency/minor units, FX, tax, fees và reporting window nhất quán.
- [ ] Finance cut-off/refund latency có snapshot/revision policy.
- [ ] Revenue per assigned user bao gồm users có doanh thu bằng 0.
- [ ] Revenue variance/CI không được bịa từ hai totals.
- [ ] Incremental costs/marketing spend chỉ được trừ khi chưa nằm trong revenue.
- [ ] LTV projections khác actual realized revenue.

### 27.6. Bảo mật, guardrails và quyết định

- [ ] No cross-account U7→U8 data/analytics/entitlement leak.
- [ ] No lost outbox/duplicate server acceptance.
- [ ] No unconsented tracking hoặc permission coercion.
- [ ] Stability, retention, refunds, support/opt-out outcomes được review.
- [ ] BI privacy access, minimum cohort size/retention phù hợp.
- [ ] Chưa có experimental validity hoặc finance data → Hold/Inconclusive.
- [ ] Hard safety fail → Stop/mitigate ngay, không chờ p-value.
- [ ] Positive point estimate nhưng negative contribution → không auto Ship.
- [ ] Decision memo nêu effect, CI, cost, missingness, assumptions và owner.
- [ ] Sau rollout có monitoring và backout plan, không bỏ người dùng offline.
- [ ] All missing tests được ghi `NOT_RUN` thay vì PASS.

### 27.7. Bản ghi nghiệm thu

~~~text
Experiment ID and source of hypothesis:
Randomization unit, eligibility and assignment integrity:
Variants, exposure and config versions:
Android/iOS build IDs, SDK inventory:
Metric definitions and time origin:
Data snapshot, maturity and reconciliation freeze:
Control/treatment assigned users:
Conversion rates, absolute/relative lift and uncertainty:
D1/D7/D30 retention and confidence:
Gross/net/store/PSP revenue definitions and uncertainty:
Attributed metrics (reported, not causal):
Incremental costs and contribution:
Safety/privacy/performance guardrails:
SRM, missingness, platform/OS analyses:
Decision Ship/Hold/Rerun/Stop with approval:
Post-rollout monitoring and release owner:
~~~

## 28. Hai mươi bài tập thực hành độc lập

**Quy ước:** Mỗi bài là **một tình huống riêng**, không cộng số giữa các bài; các con số đều synthetic. Những bài không cho variance/sample-size/transaction-level data **không yêu cầu tự bịa p-value, CI hoặc số tiền refund chưa biết**. Khi cần, ghi điều kiện thiếu và đề xuất dữ liệu phải lấy. Tách lời giải của chính bạn khỏi phần đáp án ở mục 29.

### Bài tập 1 — Attribution và tăng trưởng thật

Partner báo nhóm B có 5.100 attributed installs, A có 3.500; cả hai có 10.000 assigned new accounts và cùng verified signup count. Tính mức tăng tuyệt đối và tương đối của attributed installs. Có đủ căn cứ nói B tạo thêm tương ứng số người dùng không? Bạn sẽ kiểm ba nguồn dữ liệu nào?

### Bài tập 2 — Đo activation đã được xác minh

Experiment random 10.000 users vào A và 10.000 users vào B. Backend xác nhận A 2.000 users, B 2.300 users có ít nhất một phiếu accepted trong 7 ngày. Tính conversion rates, **absolute lift theo điểm phần trăm**, relative lift và số verified activations thêm trên 10.000 treatment users theo point estimate.

### Bài tập 3 — Multiple events cùng user

A có 100 assigned users, trong đó 40 users gửi tổng cộng 120 `inspection_upload_attempt` nhưng chỉ 30 users có một hoặc nhiều `inspection_accepted_server`; 5 accepted operations retry 3 lần. Nếu activation là distinct users với accepted operation, numerator/denominator đúng là gì? Sai lệch nào xuất hiện nếu COUNT(attempts)?

### Bài tập 4 — Tính retention D7

Trong hai cohorts D7 đã đủ trưởng thành, A có 3.000 retained/10.000 assigned; B có 3.150/10.000. Tính rates, absolute/relative difference. Nếu B mới assigned được 3 ngày, có thể gán D7 chưa đến thành 0 để so không?

### Bài tập 5 — Exact D7 và rolling retention

Một account assigned ngày 1 theo UTC, hoạt động vào ngày 3 nhưng **không** hoạt động ngày 8 (D7 theo calendar UTC). Theo định nghĩa có hoạt động trong 7 ngày đầu, user được tính; theo **exact-day D7** có được tính không? Nêu vì sao hai dashboard có số khác nhau mà không nhất thiết lỗi.

### Bài tập 6 — Offline event đến muộn

U7 assigned ngày 0, lưu một phiếu offline ngày 6, backend accepted ngày 9. Hai metric contracts: `server_activation_7d_v1` dựa accepted timestamp, `verified_occurrence_7d_with_grace` dựa signed/bounded occurred timestamp nhận không muộn hơn ngày 10. Với điều kiện event hợp lệ, chỉ số nào tính conversion? Rủi ro khi tin client clock là gì?

### Bài tập 7 — Revenue per assigned user

Hai nhóm 10.000 users mỗi nhóm. Finance đã đối soát net 400 triệu VND A và 430 triệu VND B theo cùng cut-off. Tính net revenue per assigned user, difference và relative lift. Có thể tuyên bố revenue lift statistically significant chỉ với tổng tiền này không?

### Bài tập 8 — Contribution sau chi phí

Tiếp tục bài riêng này với difference net revenue **30 triệu VND** và treatment incremental cost **50 triệu VND**, không có thêm spend/fees chưa xét. Tính incremental contribution và cost per treatment user. Nếu finance đã trừ một khoản phí trong net revenue thì khi tính costs cần lưu ý gì?

### Bài tập 9 — Gross vs net khi refunds

Control gross 440 triệu/refunds 30 triệu; treatment gross 500 triệu/refunds 120 triệu; giả định không có điều chỉnh nào khác. Tính gross lift, net revenues, net difference và kết luận treatment có tăng tiền thực không?

### Bài tập 10 — Store notifications bị trùng

Một purchase iOS có một StoreKit client event, hai App Store Server Notifications (một duplicate), một transaction history result và một Finance row. Khi query doanh thu, làm sao biết đây là một purchase lifecycle? Key nào quan trọng và làm sao cập nhật refund/revocation?

### Bài tập 11 — iOS attribution postback bị ẩn dữ liệu

AdAttributionKit nhận 1.000 postbacks; trong đó 400 có conversion value null/suppressed do privacy tier. Một analyst muốn tính 400 users có revenue=0. Đánh giá lập luận và đề xuất cách báo missingness không vi phạm privacy. Vì sao không thể khôi phục user-level revenue từ postback bị ẩn chỉ bằng “join IDFA”?

### Bài tập 12 — Android referrer và reinstall

Một user cài lại Field Inspection trên Android ba lần từ Play; Referrer API có thể trả referrer sau mỗi install/reinstall. Analytics ghi ba `first_open` và một verified account U7. Nếu báo cáo acquisition đo unique paying accounts, numerator đúng là bao nhiêu khi U7 trả tiền một lần? Referrer nên dùng làm gì?

### Bài tập 13 — Sample-ratio mismatch

Experiment dự kiến 50:50 trên 20.000 assignments nhưng bảng export hiện 9.000 control và 11.000 treatment. Có nên tiếp tục kiểm p-value của conversion B ngay? Nêu ít nhất năm nguyên nhân kỹ thuật/phân tích cần kiểm, phân biệt raw assignment ledger và client event export.

### Bài tập 14 — Fixed-horizon peeking

Một nhóm dự kiến chạy 14 ngày nhưng xem p-value mỗi giờ và dừng ngày 3 khi thấy `p=0,04`, không có sequential design. Vì sao kết luận “95% chắc thắng” có rủi ro? Đề xuất stopping/evidence plan đúng, ngoại lệ cần dừng sớm ngay.

### Bài tập 15 — Random theo organization

20.000 users thuộc 40 doanh nghiệp; variant được random theo **doanh nghiệp** để tránh coworkers nhìn hai onboarding khác nhau. Analyst dùng simple two-proportion SE coi 20.000 users độc lập. Vì sao cách này có thể sai, cần điều chỉnh ở cấp nào và dữ liệu bổ sung gì?

### Bài tập 16 — Khoảng tin cậy conversion

Độc lập hai nhóm 10.000 users; A 20%, B 23%. Dùng \(SE=\sqrt{p_A(1-p_A)/n_A+p_B(1-p_B)/n_B}\) và CI Wald 95% gần đúng cho **absolute difference**. Tính SE và CI theo điểm phần trăm, nêu ít nhất ba giả định làm phép tính có thể không hợp lệ.

### Bài tập 17 — SQL join làm nhân doanh thu

Account C1 có 4 events và 2 purchases lần lượt 20.000 và 30.000 VND. Nếu SQL join rows client events × transactions rồi `SUM(purchase_amount)`, kết quả sai là bao nhiêu, đúng là bao nhiêu và phải sửa query ở grain nào?

### Bài tập 18 — Heavy-tail revenue

B có tổng net revenue cao hơn A 30 triệu trên 10.000 users mỗi nhóm, nhưng 29 triệu chỉ đến từ một khách trả nhiều tiền. Có thể kết luận B là winner về revenue không? Hãy nêu phương pháp kiểm robust và chỉ số cần có trước khi kết luận statistical/economic effect.

### Bài tập 19 — Consent và cross-account leakage

Trong cùng app, U7 logout, U8 login; telemetry SDK giữ stable user ID U7 và gắn event mua của U8 sang U7. Một engineer đề xuất dùng email hashes + device fingerprint để “sửa attribution”. Đánh giá tác động dữ liệu, bảo mật/quyền riêng tư và giải pháp phân tách scope/verification an toàn.

### Bài tập 20 — Thiết kế kiểm thử 14 ca trước Ship

Lập tối thiểu **14 Given–When–Then tests** cho `EXP-ONB-42` bao gồm: A/B assignment stable; SRM; Android/iOS release & SDK identity; Firebase/Remote Config exposure; onboarding conversion server accepted; D7 exact-day + offline; Install Referrer/AdAttributionKit null; store purchase/RTDN/refunds; SQL join dedup; revenue per user; cost/contribution; U7 1.000 records/200 pending; U7/U8 isolation; privacy/guardrails; QA/decision memo.

Mỗi test phải ghi `owner, build/version, fixture, source/provider, metric contract, UTC window, preconditions, steps, expected, actual, evidence, status`. Có một test âm tính với **refund**, một với **SDK thiếu consent**, một với **SRM**, một test **không đếm attribution là incrementality**, một test **không xóa outbox**, và ghi `NOT_RUN` cho mọi bước chưa có tài khoản hoặc nguồn số liệu thực.

## 29. Gợi ý đáp án và tự kiểm tra

<details>
<summary>Mở lời giải tham khảo cho 20 bài tập</summary>

**Bài 1 — Attribution.** Delta = 5.100−3.500 = **1.600** reported attributed installs, relative = \(1600/3500\times100\approx45,71\%\). Không suy có thêm 1.600 unique users vì campaigns có thể reassign credit, reinstalls/modeling/measurement differences. Kiểm (1) backend verified unique new accounts theo cohort, (2) store/analytics install eligibility và reinstall/source, (3) partner model/windows/AdAttributionKit/Play Referrer; nếu là paid campaign cần valid holdout để ước lượng incremental installs.

**Bài 2 — Activation.** A = 2.000/10.000 = **20%**, B = 2.300/10.000 = **23%**, absolute lift **+3 điểm phần trăm**, relative **+15%**, treatment tạo thêm **ước tính 300 verified activations trên 10.000 assigned accounts** so với giả định giữ baseline 20% (dựa điểm ước lượng, không phải con số causal tuyệt đối đã kiểm ngoài sample). Không gọi +15 điểm phần trăm.

**Bài 3 — Multiplicity.** 30 distinct accounts có ≥1 server-accepted operation trong 7d, denominator 100, activation **30%**. `120 upload attempts` không là 120 conversions; 5 accepted operations retry 3 lần vẫn chỉ là cùng canonical operations. Dùng `EXISTS`/distinct accounts và backend operation ID để dedup; một account có nhiều accepted inspections vẫn chỉ tính một lần.

**Bài 4 — Retention.** A 30%, B 31,5%, absolute +1,5 điểm phần trăm, relative \((31,5−30)/30=5\%\). Với users mới assigned 3 ngày, D7 chưa trưởng thành, không xem là churn; chỉ tính matured cohorts hoặc ghi N/A/pending maturity, tránh selection imbalance.

**Bài 5 — Hai định nghĩa giữ chân.** User có hoạt động trong early seven-day period nên có thể được tính theo rolling retention nếu window chứa ngày 3. Nhưng **exact D7 theo calendar UTC ngày 8** không có activity, nên không retained exact D7. Khác biệt là metric contract/denominator/time-window, không nhất thiết ingestion bug.

**Bài 6 — Offline.** Theo strict `server_activation_7d_v1`, accepted day9 **không tính**; theo verified-occurrence metric (occurred day6, nhận day9 trước day10 và được xác thực) **có thể tính** nếu toàn bộ policy/clock safeguards thỏa. Client clock có thể sai/tampered, event có thể replay hoặc thiếu authZ; phải bounding, idempotency và audit, không tự dùng local timestamps để cấp entitlement.

**Bài 7 — ARPU.** A = 400.000.000/10.000 = **40.000 VND/user**; B = 430.000.000/10.000 = **43.000 VND/user**, delta **3.000 VND**, relative **+7,5%**. Không có per-user revenue variance/distribution, nên **không thể kết luận significance/CI** từ totals; cần reconciled per-unit records và phương pháp inference phù hợp.

**Bài 8 — Incremental contribution.** Net revenue delta 30m−incremental cost 50m = **−20m VND**; extra cost per 10.000 treatment users = **5.000 VND/user**. Nếu store fees/tax đã được trừ trong net revenue, không trừ lần hai; nêu rõ net revenue definition và chi phí được tính mới/thật sự incremental.

**Bài 9 — Refunds.** Gross difference +60 triệu (500−440); giả định net = gross−refunds: A = 440−30 = **410m**, B = 500−120 = **380m**, net delta **−30m VND**. Kết luận gross tăng nhưng net giảm; cần xác minh refunds/chargebacks/FX/taxes theo policy trước khi nói về profitability.

**Bài 10 — One transaction lifecycle.** Client event, notifications và history là nhiều **signals của cùng store transaction**. Server dedup theo verified transaction ID/originalTransactionId lineage phù hợp product/renewal, ghi unique canonical ledger events và state transitions; notification chỉ kích hoạt verify mới, không thêm “một khoản mua” lần nữa. Refund/revocation ghi negative adjustment/cập nhật entitlement theo verified store state và snapshot.

**Bài 11 — Privacy null.** Không có cơ sở gán 400 postbacks bị suppress = 400 users không mua; null là **missing due to privacy** và postbacks không mặc định là 1 unique user/transaction. Báo số 400/1.000 = **40% postbacks thiếu conversion value**, phân nhóm ở cấp cho phép, kiểm OS/campaign/window và model/provider lag. Không ghép IDFA/email/device fingerprint trái consent/threshold để lấy user-level revenue; dùng store-verified aggregate/first-party authorized experiment outcomes riêng.

**Bài 12 — Play referrer/reinstall.** Một verified account U7 trả tiền một lần => **một unique paying account**, dù có ba installs/first opens. Install Referrer dùng phân tích nguồn cài/campaign theo policy, có thể đổi sau reinstall; không tự là source of truth cho payment/referral rewards. Dedupe theo authorized account/payment mapping và giữ metrics per install riêng khi cần, không fingerprint.

**Bài 13 — SRM.** Không vội công bố p-value conversion. Kiểm ít nhất: raw server ledger ratio, eligibility filters, duplicate/reinstall accounts, variant assignment hashing, analytics SDK startup/crashes, OS/version targeting, consent differences, late offline event arrivals, event/schema version và join cardinality. Nếu ledger 50:50 nhưng export 9k/11k, lỗi có thể ở analytics collection/filter; nếu ledger cũng lệch, xem randomization. Ghi limitation/invalidate/rerun theo severity.

**Bài 14 — Peeking.** Fixed-horizon frequentist p-value đọc lặp và chọn thời điểm thấp nhất làm tăng false-positive risk, không có nghĩa “95% chance B tốt”. Pre-register 14 ngày, sample-size/MDE, metric contract và analysis plan, chỉ kiểm decision p-value sau freeze (guardrail monitoring riêng) hoặc dùng valid sequential method với spending rule. **Safety exception:** nếu phát hiện mất dữ liệu, security leak hoặc severe crash, dừng/contain ngay, không cần chờ significance.

**Bài 15 — Cluster.** Accounts trong cùng company chia dữ liệu/workflow và treatment shared nên observations correlated. Với chỉ 40 organizations, standard error dựa 20.000 independent units có thể quá nhỏ, false confidence. Dùng **cluster-level analysis**, cluster-robust SE/randomization inference/hierarchical model phù hợp và báo số clusters, size imbalance, intracluster correlation, assignment scheme. Không chia nhóm theo organization rồi test chi-square users như hoàn toàn độc lập.

**Bài 16 — CI conversion.** \(SE=\sqrt{0,2(0,8)/10.000+0,23(0,77)/10.000}\approx0,00581\) (0,581 điểm %). Effect \(0,23−0,20=0,03\), Wald 95% CI khoảng \(0,03\pm1,96(0,00581)=[0,0186;0,0414]\), tức **+1,86..+4,14 điểm phần trăm**. Assumptions: independent randomized accounts, Bernoulli outcomes/accurate dedup, no cluster interference, equal pre-registered window/matured cohorts, no severe SRM/missingness, no sequential peeking or multiple-testing adjustment not addressed.

**Bài 17 — SQL multiplication.** Join 4 events × 2 transactions tạo 8 rows, mỗi transaction xuất hiện bốn lần. Sai `SUM=4×(20.000+30.000)=200.000 VND`, đúng **50.000 VND**. Cần aggregate **canonical unique store transactions/adjustments theo account** trước khi join một row per account với assignment; nếu cần engagement, cũng aggregate events per account trước. Kiểm PK, unique ledger IDs và reconciliation.

**Bài 18 — Revenue heavy-tail.** Không đủ bằng chứng winner khi 29/30 triệu effect do một account và chưa có per-user variance/CI. Kiểm audit transaction/refund/outlier, bootstrap **theo randomized unit/cluster**, robustness pre-registered (winsorized/capped metrics nếu có), median/quantiles, sensitivity excluding influential account **chỉ như exploratory**, contribution after costs và longer-term retention. Không loại whale sau kết quả để có p-value đẹp hoặc bịa significance.

**Bài 19 — Cross-account leak.** SDK context U7 gắn vào U8 là **data integrity/privacy incident** và có thể làm hỏng revenue attribution, entitlement/account isolation. Dừng/scrub unsafe collection, đánh giá retention/vendor access, reset user context đúng session, cancel/generation-guard delayed callbacks, kiểm server authZ và verified transaction-to-account mapping. Hash email ổn định vẫn có re-identification/tracking risks; fingerprinting không thay consent/assignment integrity, không được dùng để lách Apple/Android privacy.

**Bài 20 — 16 test GWT gợi ý.** (1) Stable account A/B assignment Android+iOS; (2) SRM raw ledger; (3) binary/SDK/config identity; (4) treatment render exposure-once; (5) offline client events/dedup; (6) verified server activation; (7) D7 UTC exact-day maturity; (8) delayed occurrence D6/accept D9; (9) Play Referrer reinstall attribution not account; (10) AdAttributionKit null/suppressed not zero; (11) negative pending/refunded StoreKit/Play RTDN reconciliation; (12) SQL multiply join prevented; (13) gross/net revenue and contribution; (14) U7 old→new app with 1.000/200 preserved; (15) U7→U8 isolation and SDK consent negative; (16) rollout decision memo with uncertainty/owner/audit. Mỗi test phải có actual steps/observed evidence/version/role/status; account hoặc thiết bị chưa có thì **NOT_RUN**, không giả đã chạy.

</details>

## 30. Nguồn chính thức để kiểm tra API và các kết quả thí nghiệm

Các tài liệu chính thức dưới đây giải thích phần measurement APIs, dữ liệu transaction và công cụ experiments trên mobile. **Quy định attribution privacy, Firebase statistical outputs, Billing, App Store Server API và Firebase export có thể thay đổi**; đội triển khai phải đọc đúng phiên bản SDK/OS/docs tại ngày dùng. Các link không là bằng chứng Field Inspection đã cài các hệ thống đó hoặc số trong bài là dữ liệu thực.

### 30.1. Apple iOS attribution và privacy

1. **AdAttributionKit overview:** https://developer.apple.com/documentation/adattributionkit
2. **Receiving ad attributions and postbacks:** https://developer.apple.com/documentation/adattributionkit/receiving-ad-attributions-and-postbacks
3. **Apple Ad Attribution:** https://developer.apple.com/app-store/ad-attribution/
4. **SKAdNetwork in StoreKit:** https://developer.apple.com/documentation/storekit/receiving-ad-attributions-and-postbacks
5. **App Tracking Transparency:** https://developer.apple.com/documentation/apptrackingtransparency
6. **App Privacy in App Store Connect:** https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy

**Áp dụng:** AdAttributionKit/SKAdNetwork postbacks chịu giới hạn attribution windows, postback timing và privacy tiers, có thể có giá trị null/censored. Không tái nhận dạng users để join postbacks vào doanh thu backend hoặc đánh “null = 0 purchases”. Để ước lượng incremental marketing effects cần holdout/causal design riêng.

### 30.2. Apple store transactions và refunds

1. **App Store Server API:** https://developer.apple.com/documentation/appstoreserverapi
2. **Get Transaction History:** https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history
3. **Get Refund History:** https://developer.apple.com/documentation/appstoreserverapi/get-refund-history
4. **App Store Server Notifications V2:** https://developer.apple.com/documentation/appstoreservernotifications
5. **StoreKit:** https://developer.apple.com/documentation/storekit

Các endpoints trả trạng thái/transaction history, có thể gồm refunded/revoked và phân trang. Backend phải verify signed data, xử lý duplicate/out-of-order lifecycle events, duy trì canonical ledger và áp accounting policy. **Không coi transaction count từ API là net revenue trực tiếp**.

### 30.3. Google Play Install Referrer và Billing

1. **Play Install Referrer Library:** https://developer.android.com/google/play/installreferrer/library
2. **Integrate Google Play Billing with backend:** https://developer.android.com/google/play/billing/backend
3. **Real-time Developer Notifications:** https://developer.android.com/google/play/billing/rtdn-reference
4. **One-time purchase lifecycle:** https://developer.android.com/google/play/billing/lifecycle/one-time
5. **Google Play Billing overview:** https://developer.android.com/google/play/billing
6. **Google Play Developer API:** https://developers.google.com/android-publisher

**Áp dụng:** Play Install Referrer cung cấp referral information khi Play service hỗ trợ; không là authorized account or purchase source. Billing RTDN thông báo state changed và cần query backend/API để lấy verified latest status; voided/refunded transactions phải được phản ánh trong revenue ledger.

### 30.4. Firebase experiments, Analytics và data export

1. **Firebase A/B Testing:** https://firebase.google.com/docs/ab-testing/
2. **A/B Testing concepts and methodology:** https://firebase.google.com/docs/ab-testing/ab-concepts
3. **Remote Config experiments:** https://firebase.google.com/docs/ab-testing/abtest-config
4. **Firebase Remote Config:** https://firebase.google.com/docs/remote-config
5. **Google Analytics for Firebase:** https://firebase.google.com/docs/analytics
6. **Firebase Analytics BigQuery export:** https://firebase.google.com/docs/projects/bigquery-export

**Áp dụng:** Firebase experiment metrics có thể có conversion, retention, revenue, crash guardrails và thống kê; leader determination dựa goal metric và platform methodology có thể đổi. Không xem Firebase “leader” là Finance-approved incremental contribution hoặc bỏ qua khác biệt nguồn dữ liệu.

### 30.5. Phương pháp thống kê và thực hành đúng

1. **NIST Engineering Statistics Handbook:** https://www.itl.nist.gov/div898/handbook/
2. **Google Research — controlled experiments publications:** https://research.google/pubs/
3. **OpenTelemetry semantic conventions:** https://opentelemetry.io/docs/specs/semconv/
4. **OWASP Mobile Application Security Verification Standard:** https://mas.owasp.org/MASVS/

Khi dùng confidence intervals/p-values/sequential testing/cluster inference hoặc revenue bootstrap, phải ghi **assumptions** và đúng randomized unit. References không thay statistical design review; việc áp dụng cho user data phải đáp consent/retention/Access Control.

### 30.6. Verification sheet trước công bố

~~~yaml
# Checklist minh họa, không phải báo cáo đã thực hiện.
experiment_id: "EXP-ONB-42"
owner: "ASSIGN_REAL_OWNER"
design_pre_registered: "NOT_RUN"
assignment_unique_and_srm: "NOT_RUN"
platform_versions_verified: "NOT_RUN"
metrics_contract_version: "v1"
client_server_reconciliation: "NOT_RUN"
retention_maturation: "NOT_RUN"
store_transaction_reconciliation: "NOT_RUN"
refund_cutoff_verified: "NOT_RUN"
revenue_variance_and_ci: "NOT_RUN"
attribution_scope_and_privacy: "NOT_RUN"
offline_data_integrity: "NOT_RUN"
guardrails_checked: "NOT_RUN"
decision_approved: "PENDING"
evidence_as_of_utc: "FILL_ACTUAL"
~~~

**NOT_RUN** là trạng thái đúng khi chỉ có tài liệu/mã mẫu. Không ghi PASSED khi chưa truy cập nguồn được phép hoặc chạy tests.

## 31. Tổng kết

**Số attribution được báo cáo không phải bằng chứng rằng một can thiệp đã tạo ra tăng trưởng tăng thêm.** Partner, Play Install Referrer và AdAttributionKit/SKAdNetwork trả lời câu hỏi *ai được ghi công theo quy tắc/khung thời gian và mức riêng tư nào*. Một A/B test hoặc causal holdout hợp lệ mới có thể trả lời tốt hơn *người dùng sẽ làm gì nếu không có treatment*. Do đó báo cáo cần tách ba lớp: **reported attribution**, **observed/reconciled outcomes** và **estimated incremental effects**.

Muốn đo conversion/retention chính xác trên Android/iOS, **server-authoritative assignment và accepted-operation ledger** phải giữ một randomized unit ổn định, dedup retries, bảo toàn account boundaries, và định nghĩa time origin/D7/7-day window nhất quán. App có Room/SwiftData và hàng đợi ngoại tuyến phải ghi rõ **event occurred vs received vs server accepted**, không đếm thao tác lưu local thành server-verified activation hoặc coi client không online là chắc chắn churn. Cohorts chưa đủ trưởng thành, SRM và missingness là các hạn chế cần công bố.

Doanh thu có nhiều trạng thái hơn một event `purchase_success`. **StoreKit/App Store Server API, Google Play Billing/Developer API hoặc PSP/Finance tương ứng** cần đối soát purchase IDs, renewals, pending, refunds, chargebacks, revoked entitlements, currency/fees/taxes và reconciliation freeze. Tổng revenue theo account cần pre-aggregate tránh nở dòng SQL, và phân tích ITT tính **cả users có doanh thu bằng 0**. Đừng bịa confidence interval của revenue chỉ từ hai tổng đã cộng.

Trong case `EXP-ONB-42`, activation tăng **20%→23% (+3 điểm phần trăm)**, D7 retention **30%→31,5% (+1,5 điểm phần trăm)** và net revenue/user **40.000→43.000 VND (+7,5%)**. Nhưng chi phí tăng thêm **50 triệu VND** vượt net revenue uplift **30 triệu VND**, nên incremental contribution theo point estimates là **−20 triệu VND**; attribution partner báo installs +45,71% **không** biến kết quả này thành lợi nhuận hoặc incremental customers. Quyết định hợp lý cần uncertainty, refund cut-off, dài hạn D30/LTV và guardrails đã xác minh.

**An toàn và quyền riêng tư là ranh giới không mặc cả.** Đừng fingerprint users, lấy raw tokens/ảnh/GPS vào analytics, hoặc dùng feature flag thay server authZ. Một variant xóa 200 pending outbox của U7, rò dữ liệu sang U8, gây lỗi permission hay ép người dùng đồng ý tracking phải bị chặn bất kể conversion cao. Dữ liệu Mobile SDK, crash, Play/App Store và server cần được đọc với đúng coverage, thời gian và consent.

Bộ **80 ca GA-01..GA-80**, checklist và **20 bài tập có đáp án** là đặc tả học tập, không phải kết quả đã chạy. Với thử nghiệm thật, team phải để lại experiment preregistration, metric contracts, code/SQL versions, assignment ledger, reconciled financial snapshots, statistical uncertainty, safety QA và decision log có owner. Nếu chưa đủ bằng chứng, kết luận **Hold/Rerun/Inconclusive** có giá trị hơn một “Winner” đẹp nhưng sai.

Nguyên tắc ghi nhớ: **đo theo randomized unit, xác minh hành động có giá trị, đối soát tiền và giữ chân, kiểm tính nhân quả cùng độ bất định, rồi quyết định dựa trên giá trị tăng thêm và sự an toàn của người dùng — không dựa một mình vào số attribution báo cáo.**
