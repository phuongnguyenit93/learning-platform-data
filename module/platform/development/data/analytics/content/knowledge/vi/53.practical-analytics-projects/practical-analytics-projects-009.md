# Điều tra tỷ lệ kích hoạt giảm sau khi cập nhật ứng dụng

## 1. Bối cảnh dự án

Sau khi phát hành phiên bản ứng dụng mới, dashboard sản phẩm hiển thị tỷ lệ kích hoạt người dùng giảm. Nhóm sản phẩm lo ngại onboarding mới gây khó khăn, nhưng nhóm marketing cho biết cơ cấu người dùng mới cũng thay đổi trong cùng giai đoạn. Data Engineering nghi ngờ một event client bị thiếu sau khi đổi SDK.

Ba câu chuyện đều có thể giải thích một phần số liệu:

1. **Hành vi thật thay đổi:** người dùng gặp lỗi hoặc thêm bước trong onboarding nên ít hoàn tất hành động đầu tiên.
2. **Thành phần cohort thay đổi:** tỷ trọng iOS/Android, kênh acquisition hoặc thị trường thay đổi, kéo tỷ lệ tổng xuống.
3. **Cách đo thay đổi:** event kích hoạt không được ghi nhận nhất quán sau cập nhật, khiến dashboard báo thấp hơn thực tế.

Nhiệm vụ của analyst là điều tra có trình tự, phân biệt thay đổi hành vi với thay đổi population và measurement, sau đó đưa ra khuyến nghị có mức độ chắc chắn phù hợp. Một biểu đồ before–after chưa đủ để kết luận bản cập nhật gây ra mức giảm.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài thuộc chương **Dự án thực hành** này mô phỏng một dự án điều tra end-to-end: từ nhận diện tín hiệu bất thường, xác minh metric và nguồn, phân rã theo cohort, kiểm tra giả thuyết đến thiết kế xác nhận và báo cáo.

**Toàn bộ tên phiên bản, số liệu, ngày tháng, nguồn và kết quả trong bài là dữ liệu tổng hợp phục vụ học tập.** Chúng không mô tả sự cố hoặc hệ thống thực tế.

## 2. Mục tiêu học tập

Sau dự án, người học có thể:

1. Chuyển cảnh báo “activation giảm sau release” thành câu hỏi phân tích và estimand rõ ràng.
2. Định nghĩa activation, population, denominator và cửa sổ D7.
3. Kiểm tra cohort maturity, source of truth, event coverage và thay đổi instrumentation.
4. Phân rã biến động tổng thành thay đổi within-segment và composition/mix.
5. So sánh nền tảng, phiên bản ứng dụng và acquisition cohorts mà không nhầm tương quan với nhân quả.
6. Phân biệt metric behavior với metric logging/measurement.
7. Tính effect size, confidence interval và các guardrails cơ bản.
8. Thiết kế follow-up experiment hoặc rollout có nhóm đối chứng.
9. Xây dựng truy vấn SQL và phân tích bằng Python/R có thể tái lập.
10. Ghi assumptions, data-quality issues, limitations và quyết định.
11. Viết executive summary cùng kế hoạch hành động.

## 3. Project brief

| Hạng mục | Định nghĩa trong bài tập |
| --- | --- |
| Business owner | Product Growth Lead (vai trò giả định) |
| Analyst | Data Analyst phụ trách activation funnel |
| Engineering partner | Mobile/Data Engineering |
| Marketing partner | Acquisition Operations |
| Trigger | Dashboard báo activation giảm sau app release |
| Decision cần hỗ trợ | Có nên rollback, hotfix, tiếp tục rollout hay điều tra thêm? |
| Population | Người dùng mới đủ điều kiện, có signup hợp lệ |
| Primary outcome | Hoàn tất hành động kích hoạt đầu tiên trong 7×24 giờ sau signup |
| Đơn vị phân tích | Một canonical user mới |
| So sánh ban đầu | Cohort trước và sau ngày release |
| Thời gian | 28 ngày trước và 28 ngày sau release, tất cả cohort đã đủ D7 |
| Deliverables | Metric audit, cohort analysis, root-cause hypotheses, validation plan, decision memo |

## 4. Câu hỏi kinh doanh và câu hỏi phân tích

**Câu hỏi kinh doanh:** “Tỷ lệ kích hoạt giảm sau cập nhật ứng dụng có phải do trải nghiệm mới gây ra không, và cần hành động gì?”

Chuyển thành các câu hỏi có thể kiểm tra:

1. Activation rate theo định nghĩa ổn định có thực sự giảm không?
2. Mức giảm xuất hiện ở iOS, Android hay cả hai?
3. Mức giảm tập trung ở phiên bản mới hay đã xuất hiện trước khi cập nhật?
4. Tỷ trọng platform/acquisition/market có thay đổi không?
5. Client event coverage có thay đổi theo release không?
6. Người dùng rơi khỏi funnel ở bước nào?
7. Crash, latency, permission hoặc API errors có tăng không?
8. Sau khi điều chỉnh mix và xác minh measurement, còn tín hiệu hành vi nào cần điều tra?
9. Thiết kế nào có thể xác nhận tác động nhân quả của thay đổi ứng dụng?

Không bắt đầu bằng một giả thuyết duy nhất “release làm activation giảm”. Hãy giữ các cách giải thích cạnh tranh cho tới khi có bằng chứng phân biệt.

## 5. Định nghĩa activation trước khi truy vấn

Trong bài tập, **activation D7** được định nghĩa:

> Một canonical user mới có ít nhất một hành động cốt lõi hợp lệ được backend xác nhận trong khoảng từ thời điểm signup đến trước thời điểm signup cộng 7×24 giờ.

Metric:

\[
Activation\ Rate_{D7}
=\frac{\text{Eligible new users activated within D7}}
{\text{Eligible new users with a mature D7 window}}.
\]

Các nguyên tắc:

- **Grain:** một dòng cho mỗi canonical user mới.
- **Time origin:** signup_at.
- **Window:** [signup_at, signup_at + 7 days).
- **Numerator:** có ít nhất một activation state hợp lệ từ source of truth.
- **Denominator:** signup hợp lệ và đã đủ 7 ngày theo data cutoff.
- **Test/internal accounts:** loại theo quy tắc được định trước.
- **Pending/not mature:** không tính là chưa kích hoạt.
- **Duplicate events:** không làm một user được đếm nhiều lần.

Nếu sản phẩm định nghĩa activation bằng một hành động khác, phải đổi metric contract và tạo version mới. Không âm thầm thay định nghĩa giữa pre và post.

## 6. Population, cohort và mốc thời gian

Phân biệt:

- **Signup cohort:** người dùng được nhóm theo ngày/tuần signup.
- **Release exposure:** phiên bản app hoặc release flag người dùng thực sự tiếp xúc.
- **Platform:** iOS, Android, web hoặc loại khác.
- **Acquisition cohort:** nguồn/kênh thu hút người dùng.
- **Maturity:** đã đủ thời gian quan sát outcome D7 hay chưa.

Một user signup ngày cuối cùng của giai đoạn post chưa đủ D7 không thể được coi là non-activated. Nếu so sánh 28 ngày pre với 28 ngày post, cần chốt data cutoff muộn hơn ít nhất 7 ngày sau signup cuối, cộng thời gian trễ nguồn theo SLA.

## 7. Hợp đồng metric (metric contract)

| Trường | Giá trị giả định |
| --- | --- |
| Metric ID | new_user_activation_rate_d7 |
| Version | v1 |
| Unit | Canonical user |
| Numerator | Users có backend activation hợp lệ trong D7 |
| Denominator | Eligible new users đủ D7 maturity |
| Time origin | signup_at |
| Outcome source | Backend activation state |
| Diagnostic source | Client analytics activation event |
| Platform | Platform tại signup/first eligible session theo contract |
| Release version | Version được ghi trước outcome trong first eligible session |
| Exclusions | Internal/test, duplicate identity, invalid signup theo rule |
| Pending | Chưa đủ D7 hoặc backend watermark chưa complete |
| Display | Rate, pp difference, sample size, confidence interval |

Backend state là nguồn chính để đo hành vi trong case này; client event dùng để kiểm tra telemetry. Nếu backend state cũng thay đổi logic sau release, phải audit lifecycle/version trước khi gọi nó là source of truth ổn định.

## 8. Phạm vi và những gì không thuộc dự án

**Trong phạm vi:**

- Xác minh metric, cohort, denominator và data maturity.
- So sánh pre/post theo platform và version.
- Kiểm tra event instrumentation, funnel và technical guardrails.
- Phân tích composition/mix và các giả thuyết thay thế.
- Đề xuất follow-up test/rollout.

**Ngoài phạm vi ban đầu:**

- Kết luận đầy đủ về LTV hoặc retention dài hạn.
- Tái thiết kế toàn bộ onboarding.
- Dùng dữ liệu cá nhân để nhắm mục tiêu marketing.
- Đánh giá mọi thị trường/phiên bản lịch sử.
- Khẳng định causal effect chỉ bằng before–after.

Nếu điều tra phát hiện một vấn đề an toàn nghiêm trọng, escalation theo quy trình vận hành có thể cần thiết dù vấn đề đó nằm ngoài phân tích chính.

## 9. Giả thuyết cạnh tranh

| ID | Giả thuyết | Dấu hiệu dự kiến | Phép kiểm tra |
| --- | --- | --- | --- |
| H1 | Onboarding mới làm giảm hành vi activation | Backend activation D7 giảm trong nhóm tiếp xúc release | Funnel, step-level completion, randomized rollout |
| H2 | Platform mix thay đổi | Tỷ trọng iOS/Android đổi; rate trong từng platform ổn định hơn aggregate | Standardization/decomposition |
| H3 | Acquisition mix thay đổi | Channel/campaign cohort có baseline thấp tăng tỷ trọng | Channel-stratified rates |
| H4 | Client event bị mất sau update | Backend activation ổn định hơn client event; capture rate giảm | Backend/client reconciliation |
| H5 | Crash/latency/API lỗi tăng | Crash-free sessions giảm, p95 latency hoặc error rate tăng | Release telemetry |
| H6 | Cohort maturity sai | Post cohort thiếu D7 hoặc late events | Maturity/watermark audit |
| H7 | Metric definition/query thay đổi | Event name, filter, join hoặc status mapping đổi | Query/schema diff |
| H8 | Seasonality hoặc external shock | Các cohort không tiếp xúc cũng thay đổi cùng thời gian | Calendar, holdout, comparison |

Một giả thuyết có thể cùng đúng với giả thuyết khác. Ví dụ update có thể làm giảm completion thật **và** làm event logging thiếu thêm.

## 10. DAG đơn giản cho câu hỏi nhân quả

~~~mermaid
flowchart LR
    M["Platform / device mix"] --> V["App version exposure"]
    M --> Y["Activation D7"]
    A["Acquisition intent / channel"] --> V
    A --> Y
    R["Release change"] --> V
    V --> UX["Onboarding experience"]
    UX --> Y
    V --> L["Client event logging"]
    Y --> B["Backend activation state"]
    L --> D["Dashboard event metric"]
    B --> D
    S["Seasonality / campaign"] --> Y
    S --> A
~~~

Dashboard metric phụ thuộc cả hành vi thật và cách ghi event. Platform/acquisition có thể liên quan đến version exposure và activation. Seasonality/campaign có thể thay đổi cohort cùng thời điểm. DAG giúp nhìn ra lý do không thể kết luận “release gây giảm” từ một so sánh trước/sau đơn giản.

## 11. Dữ liệu giả định của dự án

Hai nguồn đo được tách riêng:

1. **Backend activation state:** authoritative outcome đã chuẩn hóa cho mục tiêu học tập.
2. **Client activation event:** event analytics dùng cho dashboard; có thể bị ảnh hưởng bởi instrumentation.

### 11.1. Cohort trước release

| Platform | Eligible users | Backend activated D7 | Backend activation rate |
| --- | ---: | ---: | ---: |
| iOS | 14.000 | 7.000 | 50,0% |
| Android | 6.000 | 2.400 | 40,0% |
| **Tổng** | **20.000** | **9.400** | **47,0%** |

### 11.2. Cohort sau release

| Platform | Eligible users | Backend activated D7 | Backend activation rate |
| --- | ---: | ---: | ---: |
| iOS | 6.000 | 2.820 | 47,0% |
| Android | 14.000 | 5.180 | 37,0% |
| **Tổng** | **20.000** | **8.000** | **40,0%** |

### 11.3. Version split trong cohort post

| Platform | Version | Eligible users | Backend activated D7 | Rate |
| --- | --- | ---: | ---: | ---: |
| iOS | Old 5.3 | 1.200 | 600 | 50,00% |
| iOS | New 5.4 | 4.800 | 2.220 | 46,25% |
| Android | Old 5.3 | 2.800 | 1.120 | 40,00% |
| Android | New 5.4 | 11.200 | 4.060 | 36,25% |
| **Tổng** | **Old 5.3** | **4.000** | **1.720** | **43,00%** |
| **Tổng** | **New 5.4** | **16.000** | **6.280** | **39,25%** |

### 11.4. Client event reconciliation

| Period | Backend activated users | Backend-activated users with matching client event | Capture rate |
| --- | ---: | ---: | ---: |
| Pre | 9.400 | 9.212 | 98,00% |
| Post | 8.000 | 7.300 | 91,25% |

Trong dữ liệu toy, các client event được đếm trong bảng reconciliation đều là event khớp với một backend activation; lỗi được mô hình hóa là **event bị thiếu**, không phải event giả. Trong dữ liệu thực, phải kiểm tra cả false positives lẫn false negatives.

Dashboard ban đầu dùng client event:

- Pre: \(9.212/20.000=46,06\%\).
- Post: \(7.300/20.000=36,50\%\).

Backend metric:

- Pre: \(9.400/20.000=47,00\%\).
- Post: \(8.000/20.000=40,00\%\).

Đây là hai metric/source khác nhau. Không cộng event counts vào backend counts hoặc coi client event bị thiếu là user không activation.

## 12. Xác nhận mức giảm ban đầu

Backend activation rate:

\[
\Delta_{\mathrm{backend}}=40{,}0\%-47{,}0\%
=\boxed{-7{,}0\ \mathrm{pp}}.
\]

Dashboard client event rate:

\[
\Delta_{\mathrm{client}}=36{,}5\%-46{,}06\%
=\boxed{-9{,}56\ \mathrm{pp}}.
\]

Như vậy, dashboard cho tín hiệu giảm mạnh hơn metric backend. Đây là lý do cần kiểm tra đồng thời **hành vi** và **đo lường**.

Với hai cohort độc lập, mỗi bên 20.000 users, khoảng Wald 95% minh họa cho backend difference:

\[
SE=\sqrt{\frac{0{,}47(0{,}53)}{20000}
+\frac{0{,}40(0{,}60)}{20000}}
\approx0{,}0049452.
\]

\[
CI_{95\%}=-0{,}07\pm1{,}96(0{,}0049452)
\approx[-0{,}07969;\ -0{,}06031].
\]

\[
\boxed{CI\approx[-7{,}97;\ -6{,}03]\ \mathrm{pp}.}
\]

Khoảng này phản ánh sampling uncertainty theo giả định users độc lập và metric/source ổn định. Nó **không loại trừ** confounding theo thời gian, mix, campaign hoặc selection vào release.

## 13. Phân rã platform mix và within-platform change

Tỷ trọng platform thay đổi rõ:

| Period | iOS share | Android share |
| --- | ---: | ---: |
| Pre | 70% | 30% |
| Post | 30% | 70% |

Tỷ lệ trong từng platform:

| Platform | Pre rate | Post rate | Within-platform change |
| --- | ---: | ---: | ---: |
| iOS | 50% | 47% | −3 pp |
| Android | 40% | 37% | −3 pp |

Để tách thành phần, chuẩn hóa post cohort về platform weights của pre:

\[
p_{\mathrm{post,standardized}}
=0{,}70(0{,}47)+0{,}30(0{,}37)
=0{,}44=44\%.
\]

Phân rã:

- **Within-platform component:** \(44\%-47\%=-3\) pp.
- **Composition component:** \(40\%-44\%=-4\) pp.
- **Total change:** \(-3-4=-7\) pp.

| Thành phần | Đóng góp vào thay đổi tổng |
| --- | ---: |
| Tỷ lệ trong platform giảm | −3,0 pp |
| Tỷ trọng chuyển sang Android có baseline thấp hơn | −4,0 pp |
| **Tổng thay đổi** | **−7,0 pp** |

Đây là decomposition theo lựa chọn reference weights đã nêu. Thứ tự chuẩn hóa khác có thể phân bổ interaction/mix khác; phải ghi công thức và reference population. Kết quả cho thấy **4 pp của mức giảm quan sát gắn với thay đổi platform mix trong decomposition này**. Nó không chứng minh nguyên nhân kinh doanh khiến mix thay đổi.

## 14. Phiên bản mới có rate thấp hơn phiên bản cũ

Trong post cohort:

\[
p_{\mathrm{old}}=1720/4000=43{,}00\%,
\]

\[
p_{\mathrm{new}}=6280/16000=39{,}25\%.
\]

\[
\boxed{p_{\mathrm{new}}-p_{\mathrm{old}}=-3{,}75\ \mathrm{pp}.}
\]

Chênh lệch này cũng xuất hiện trong từng platform:

- iOS: \(46{,}25\%-50{,}00\%=-3{,}75\) pp.
- Android: \(36{,}25\%-40{,}00\%=-3{,}75\) pp.

Đây là **association theo version trong cùng post period**. Người dùng giữ phiên bản cũ có thể khác người cập nhật về thiết bị, mức tương tác, OS, network hoặc intent. Version exposure không được randomize trong dữ liệu này. Không gọi −3,75 pp là causal effect của update.

## 15. Định lượng chênh lệch instrumentation

Client event capture rate:

\[
Capture_{\mathrm{pre}}=9212/9400=98{,}00\%,
\]

\[
Capture_{\mathrm{post}}=7300/8000=91{,}25\%.
\]

Tỷ lệ activation dashboard thấp hơn backend:

- Pre: \(47{,}00\%-46{,}06\%=0{,}94\) pp.
- Post: \(40{,}00\%-36{,}50\%=3{,}50\) pp.

Khoảng cách tăng:

\[
3{,}50-0{,}94=\boxed{2{,}56\ \mathrm{pp}}.
\]

Do đó dashboard giảm −9,56 pp, còn backend giảm −7,00 pp; **2,56 pp chênh lệch về mức giảm** tương ứng với sự suy giảm tương đối của event capture trong dữ liệu toy. Đây là reconciliation arithmetic, không khẳng định event loss là nguyên nhân duy nhất của mọi khác biệt.

## 16. Funnel step-level: tìm nơi người dùng rơi

Giả sử log funnel đã được chuẩn hóa theo user-level unique completion:

| Funnel step | Pre users | Pre / eligible | Post users | Post / eligible |
| --- | ---: | ---: | ---: | ---: |
| Eligible signup | 20.000 | 100% | 20.000 | 100% |
| Onboarding started | 19.000 | 95,0% | 19.200 | 96,0% |
| Profile completed | 15.000 | 75,0% | 14.200 | 71,0% |
| Permission step completed | 12.000 | 60,0% | 10.300 | 51,5% |
| Backend activated D7 | 9.400 | 47,0% | 8.000 | 40,0% |

Tín hiệu tập trung từ profile completion trở đi. Nhưng các hàng là **cumulative user milestones**, không phải mutually exclusive counts. Không cộng các hàng lại.

Tỷ lệ chuyển tiếp có điều kiện:

| Transition | Pre | Post |
| --- | ---: | ---: |
| Signup → onboarding start | 19.000/20.000 = 95,0% | 19.200/20.000 = 96,0% |
| Onboarding start → profile completed | 15.000/19.000 = 78,95% | 14.200/19.200 = 73,96% |
| Profile completed → permission completed | 12.000/15.000 = 80,0% | 10.300/14.200 = 72,54% |
| Permission completed → backend activation | 9.400/12.000 = 78,33% | 8.000/10.300 = 77,67% |

Đây là các transition diagnostics. Nếu milestone event bị thiếu sau release, funnel client-side cũng có thể sai. Xác minh từng step bằng backend state hoặc reconciliation trước khi quy kết UX.

## 17. Data-quality audit trước khi phân tích sâu

| Kiểm tra | Câu hỏi | Dấu hiệu lỗi |
| --- | --- | --- |
| Unique signup | Một user có nhiều signup rows không? | Duplicate denominator |
| Identity stitching | User ID đổi sau reinstall/login không? | Một người thành nhiều user |
| D7 maturity | Tất cả cohort đã đủ 7 ngày chưa? | Post bị tính thấp |
| Backend status | Status lifecycle có đổi không? | Pre/post không cùng semantics |
| Client event schema | Event name/property/version có đổi không? | Event capture giảm giả |
| Late arrival | Event đến trễ theo platform/version không? | Snapshot chưa complete |
| Timezone | Signup/event timestamps có cùng timezone? | Sai cohort/window |
| Test traffic | Internal/test users có bị trộn không? | Denominator/outcome lệch |
| Join cardinality | Join event 1-n có nhân bản user không? | Rate >1 hoặc count sai |
| Platform/version | Version được ghi tại thời điểm nào? | Misclassification/exposure bias |

Không sửa dữ liệu bằng cách drop mọi dòng không thuận tiện. Mỗi exclusion phải có rule, lý do, số lượng bị ảnh hưởng và owner xác nhận.

## 18. Cohort maturity và late events

Activation D7 yêu cầu đủ 7 ngày quan sát. Nếu dữ liệu có late-arriving events, còn cần watermark:

1. Xác định signup cuối cùng trong cohort.
2. Cộng 7×24 giờ để outcome window hoàn tất.
3. Cộng SLA trễ nguồn hoặc watermark đã xác minh.
4. Chốt data-as-of và snapshot.
5. Đánh dấu cohort provisional nếu chưa complete.

Không gán trạng thái **not observed** thành **not activated**. Tách:

- **activated:** backend state xác nhận trong D7.
- **not_activated:** đã đủ D7 và source complete nhưng không có activation.
- **pending:** chưa đủ D7.
- **unknown:** source không complete hoặc identity chưa rõ.

## 19. Timeline release và exposure

Một release timeline nên chứa:

| Mốc | Dữ liệu cần ghi |
| --- | --- |
| Code freeze | Commit/build candidate |
| Internal QA | Thiết bị/OS và test coverage |
| Rollout start | Ngày/giờ, thị trường, tỷ lệ rollout |
| Exposure | User/device thực sự nhận version/feature flag |
| Rollout ramp | 1%, 10%, 50%, 100% và thời điểm |
| Rollback/hotfix | Thời điểm, nhóm bị ảnh hưởng |
| SDK/schema update | Event name, property, payload changes |
| Marketing changes | Campaign, spend, channel mix |
| Backend changes | API, validation, eligibility, activation logic |

Ngày release trên store không đồng nghĩa mọi user cập nhật cùng lúc. Phân tích theo signup_at, first_seen_version, assignment và exposure timestamp, không chỉ cắt một ngày lịch tùy ý.

## 20. Segment plan: phân tích có mục đích

Ưu tiên các segment được xác định trước hoặc có cơ sở nghiệp vụ:

- Platform: iOS/Android.
- OS major version và device capability.
- App version tại first eligible session.
- Acquisition channel/campaign.
- Country/market ở mức an toàn và có coverage.
- New vs returning identity theo định nghĩa.
- Network class hoặc permission state nếu cần thiết và được phép.

Với mỗi segment, báo:

- Denominator và numerator.
- Rate và absolute difference (pp).
- Relative change nếu thực sự hữu ích.
- CI/uncertainty.
- Data quality/coverage.
- Segment definition và thời điểm xác định.

Tránh tạo hàng trăm cutpoints sau khi xem outcome rồi chỉ báo cáo nhóm có mức giảm lớn nhất. Nếu exploratory discovery tìm ra segment bất thường, ghi là hypothesis và xác nhận độc lập.

## 21. Chọn baseline và reference weights

Khi chuẩn hóa platform mix, ghi:

- Reference period/population.
- Weight của từng platform.
- Formula.
- Segments bị loại hoặc không có overlap.
- Cách xử lý nhóm mới xuất hiện sau release.

Trong bài này dùng pre-period weights 70% iOS và 30% Android. Nếu dùng post weights 30%/70%, câu hỏi sẽ khác. Đừng đổi weights để có decomposition thuận lợi.

## 22. Ý nghĩa thống kê và ý nghĩa sản phẩm

Một mức giảm 7 pp có thể rất đáng chú ý, nhưng cần phân biệt:

- **Statistical signal:** độ bất định của rate difference.
- **Product impact:** số user bị ảnh hưởng và bước funnel.
- **Economic impact:** giá trị activation/retention và chi phí khắc phục.
- **Operational risk:** crash, data integrity, support volume.
- **Causal attribution:** liệu release có thực sự gây ra thay đổi?

CI hẹp không giải quyết confounding. Một effect có ý nghĩa thống kê không tự cho biết mức độ nghiêm trọng hoặc ưu tiên xử lý.

## 23. Số người dùng liên quan đến mức giảm

Với 20.000 users ở mỗi kỳ:

- Nếu post giữ tỷ lệ pre 47%, số activated kỳ post kỳ vọng theo baseline là \(20.000\times0{,}47=9.400\).
- Thực tế backend post có 8.000.
- Chênh lệch quan sát: \(8.000-9.400=-1.400\) activated users so với baseline đơn giản.

Đây là **counterfactual arithmetic theo giả định giữ nguyên rate pre**, không phải 1.400 người dùng chắc chắn bị mất do app update. Platform mix, campaign, seasonality và những thay đổi khác có thể giải thích một phần.

## 24. Phân tích acquisition mix

Nếu có dữ liệu acquisition, lặp lại decomposition theo channel:

| Channel | Pre share | Pre rate | Post share | Post rate |
| --- | ---: | ---: | ---: | ---: |
| Organic | 50% | 50% | 30% | 49% |
| Paid search | 30% | 42% | 45% | 41% |
| Partner | 20% | 40% | 25% | 39% |

Các số trên chỉ minh họa. Cần tính từ user-level cohort, kiểm tra attribution window và loại trừ channel chưa rõ. Nếu paid acquisition tăng mạnh, baseline mix có thể làm activation aggregate giảm dù trong mỗi channel rate chỉ đổi nhẹ.

Không dùng last-click attribution như sự thật tuyệt đối nếu câu hỏi liên quan tới nguồn acquisition. Ghi attribution model và khả năng multi-touch.

## 25. Technical telemetry cần kết nối

Các nguồn diagnostics có thể gồm:

- Crash-free users/sessions.
- App launch failures.
- API request success rate.
- p50/p95/p99 latency.
- Onboarding step errors.
- Permission prompt display/acceptance.
- Deep-link/redirect failures.
- SDK initialization and event delivery.
- Network timeout/offline rates.
- Device/OS compatibility.

Telemetry nên được phân tích theo version, platform, OS, rollout time và user journey. Đảm bảo denominator thống nhất: crash per session khác crash per user; error count khác error rate.

## 26. Không nhầm telemetry với outcome

Crash rate tăng có thể là cơ chế giải thích activation giảm, nhưng không phải chính activation. Event delivery giảm có thể là lỗi instrumentation chứ không phải lỗi UX. Permission acceptance giảm có thể phản ánh prompt không hiển thị hoặc người dùng từ chối thật.

Tạo lineage:

**Release → app behavior → backend state → client event → dashboard metric.**

Tìm vị trí nào trong chuỗi thay đổi. Nếu chỉ quan sát event count cuối cùng, không biết người dùng không làm hành động hay hệ thống không ghi nhận hành động.

## 27. Câu hỏi cho Product và Engineering

Trong buổi review, hỏi cụ thể:

1. Release có thêm/bớt bước onboarding nào?
2. Có thay đổi copy, permission timing hoặc validation không?
3. API contract hoặc backend activation criteria có đổi không?
4. Có thay event name, property hoặc SDK version không?
5. Có lỗi tập trung ở OS/device/network nào?
6. Rollout có theo user randomization hay tự động theo store adoption?
7. Có feature flag hoặc kill switch không?
8. Có thay đổi campaign/landing page cùng thời điểm?
9. Có known incidents và thời điểm khắc phục?
10. Những user nào có thể bị ảnh hưởng ngoài cohort đã quan sát?

Ghi câu trả lời cùng owner và artifact tham chiếu. Không biến lời kể của stakeholder thành bằng chứng định lượng nếu chưa xác minh.

## 28. Kế hoạch điều tra theo thứ tự

| Bước | Công việc | Kết quả cần có |
| --- | --- | --- |
| 1 | Chốt metric contract và population | Activation D7 v1 |
| 2 | Xác minh maturity, source, query và event schema | Data-quality report |
| 3 | Tái tạo pre/post aggregate từ backend | Reconciled headline |
| 4 | Phân rã platform/acquisition mix | Within vs composition effects |
| 5 | Kiểm tra version và funnel steps | Candidate product/technical failure points |
| 6 | Reconcile client events với backend state | Instrumentation gap |
| 7 | Kiểm tra campaign, seasonality và release timeline | Alternative explanations |
| 8 | Xếp hạng giả thuyết và thiết kế validation | Experiment/rollout plan |
| 9 | Viết decision memo và monitoring plan | Hành động, owner, trigger |

Không nhảy tới bước 5 khi bước 1–2 chưa đạt. Nếu metric hoặc source sai, mọi phân tích phân khúc sau đó đều có thể tạo ra câu chuyện sai.

## 29. Ma trận bằng chứng ban đầu

| Quan sát | Ủng hộ giả thuyết nào? | Chưa chứng minh điều gì? |
| --- | --- | --- |
| Backend rate 47% → 40% | Có thay đổi hành vi/measurement ở backend metric | Chưa quy kết cho release |
| Platform mix iOS 70% → 30% | H2 composition | Không giải thích hết within-platform −3 pp |
| Within-platform đều −3 pp | H1 hoặc time-varying confounding | Không tách release khỏi campaign/seasonality |
| New version thấp hơn old 3,75 pp | Association với version | Không loại selection vào version |
| Client capture 98% → 91,25% | H4 instrumentation | Không giải thích hết backend decline |
| Funnel drop từ profile/permission | H1 hoặc instrumentation step-level | Cần authoritative step source |

Ma trận giúp nhóm không biến một dấu hiệu thành kết luận quá sớm.

## 30. Ưu tiên giả thuyết

Chấm từng giả thuyết theo:

- **Impact:** nếu đúng thì ảnh hưởng activation và trải nghiệm đến đâu?
- **Evidence:** dữ liệu hiện có hỗ trợ mức nào?
- **Testability:** có thể kiểm tra nhanh và đáng tin không?
- **Decision relevance:** kết quả có làm đổi hành động không?
- **Risk:** nếu chờ xác minh thì có nguy cơ gây hại tiếp không?

Ví dụ:

| Hypothesis | Impact | Evidence hiện có | Test nhanh | Ưu tiên |
| --- | --- | --- | --- | --- |
| H4: client event loss | Trung bình, làm dashboard sai | Capture giảm rõ | Reconcile event/backend theo version | Rất cao |
| H2: platform mix | Cao với aggregate | Mix đổi 70/30 thành 30/70 | Standardize rates | Rất cao |
| H1: onboarding regression | Cao | Within-platform và version association | Funnel/technical QA + randomized test | Rất cao |
| H5: crash/latency | Có thể cao | Chưa có telemetry | Release telemetry diff | Cao |
| H3: acquisition mix | Trung bình/cao | Chưa có channel data | Stratify by channel | Cao |

Ưu tiên điều tra không đồng nghĩa xác suất giả thuyết đúng. Hãy ghi rõ cách chấm và người chịu trách nhiệm.

## 31. SQL: tạo cohort user-level đúng grain

Ví dụ giả định các bảng:

- user_signups: một hoặc nhiều signup records, có canonical_user_id.
- backend_activation_events: backend-confirmed activation events.
- client_events: client telemetry.

Cú pháp SQL theo phong cách PostgreSQL minh họa; các placeholder dạng :name đại diện cho bind parameters và cần đổi theo driver/client đang dùng:

~~~sql
WITH signup_candidates AS (
    SELECT
        canonical_user_id,
        signup_at,
        platform_at_signup AS platform,
        app_version_at_first_eligible_session AS app_version,
        ROW_NUMBER() OVER (
            PARTITION BY canonical_user_id
            ORDER BY signup_at, signup_record_id
        ) AS signup_rank
    FROM user_signups
    WHERE signup_at >= :analysis_start
      AND signup_at < :analysis_end
      AND signup_status = 'valid'
      AND is_internal = FALSE
      AND signup_at + INTERVAL '7 days' <= :data_as_of
),
eligible AS (
    SELECT
        canonical_user_id,
        signup_at,
        platform,
        app_version,
        CASE
            WHEN signup_at < :release_at THEN 'pre'
            ELSE 'post'
        END AS period
    FROM signup_candidates
    WHERE signup_rank = 1
),
backend_outcomes AS (
    SELECT
        e.canonical_user_id,
        MIN(a.activation_at) AS first_activation_at
    FROM eligible e
    LEFT JOIN backend_activation_events a
      ON a.canonical_user_id = e.canonical_user_id
     AND a.activation_type = 'core_activation'
     AND a.is_valid = TRUE
     AND a.activation_at >= e.signup_at
     AND a.activation_at < e.signup_at + INTERVAL '7 days'
    GROUP BY e.canonical_user_id
),
client_outcomes AS (
    SELECT
        e.canonical_user_id,
        MIN(c.event_time) AS first_client_activation_at
    FROM eligible e
    LEFT JOIN client_events c
      ON c.canonical_user_id = e.canonical_user_id
     AND c.event_name = 'activation_completed'
     AND c.event_time >= e.signup_at
     AND c.event_time < e.signup_at + INTERVAL '7 days'
    GROUP BY e.canonical_user_id
),
user_level AS (
    SELECT
        e.canonical_user_id,
        e.period,
        e.platform,
        e.app_version,
        CASE WHEN b.first_activation_at IS NOT NULL
             THEN 1 ELSE 0 END AS backend_activated,
        CASE WHEN c.first_client_activation_at IS NOT NULL
             THEN 1 ELSE 0 END AS client_event_seen,
        CASE WHEN b.first_activation_at IS NOT NULL
                   AND c.first_client_activation_at IS NOT NULL
             THEN 1 ELSE 0 END AS backend_activation_with_client_event
    FROM eligible e
    LEFT JOIN backend_outcomes b
      ON b.canonical_user_id = e.canonical_user_id
    LEFT JOIN client_outcomes c
      ON c.canonical_user_id = e.canonical_user_id
)
SELECT
    period,
    platform,
    app_version,
    COUNT(*) AS eligible_users,
    SUM(backend_activated) AS backend_activated_users,
    SUM(client_event_seen) AS client_event_users,
    SUM(backend_activation_with_client_event)
        AS backend_activation_with_client_event_users,
    AVG(backend_activated * 1.0) AS backend_activation_rate,
    AVG(client_event_seen * 1.0) AS client_event_rate,
    SUM(backend_activation_with_client_event) * 1.0
        / NULLIF(SUM(backend_activated), 0) AS client_capture_rate
FROM user_level
GROUP BY period, platform, app_version
ORDER BY period, platform, app_version;
~~~

Trước khi dùng query, cần xác nhận rằng canonical_user_id, signup dedup, version timing và backend activation semantics đúng với data contract. signup_record_id là tie-breaker ổn định khi hai signup có cùng timestamp; nếu schema không có trường này, dùng khóa duy nhất phù hợp. Nếu một user có nhiều identity hoặc signup hợp lệ theo business rule, logic first signup phải được sửa theo contract, không mặc định.

## 32. SQL: kiểm tra data completeness và duplicate

~~~sql
SELECT
    period,
    platform,
    app_version,
    COUNT(*) AS rows_after_user_level,
    COUNT(DISTINCT canonical_user_id) AS distinct_users,
    SUM(CASE WHEN backend_activated = 1 THEN 1 ELSE 0 END)
        AS activated_users,
    SUM(CASE WHEN client_event_seen = 1 THEN 1 ELSE 0 END)
        AS client_event_users,
    SUM(CASE WHEN backend_activation_with_client_event = 1 THEN 1 ELSE 0 END)
        AS matched_client_event_users
FROM user_level
GROUP BY period, platform, app_version;
~~~

Các invariant tối thiểu:

- rows_after_user_level = distinct_users nếu grain là một user.
- Numerator không vượt denominator.
- Rate nằm trong [0,1].
- Mỗi user chỉ thuộc một cohort/arm/version theo contract.
- Client event user không được cộng vào backend activated user.
- Pre/post window và data cutoff được ghi trong run metadata.

Trong SQL production, CTE user_level phải được materialize hoặc tái sử dụng trong cùng query; đoạn trên là minh họa kiểm tra tiếp theo, không phải chạy độc lập nếu CTE đã hết scope.

## 33. Python: nhập bảng tổng hợp và kiểm tra invariant

Ví dụ dùng pandas. Bảng được viết trực tiếp trong code để người học có thể chạy độc lập:

~~~python
import pandas as pd
import numpy as np

rows = [
    ("pre", "iOS", "5.3", 14000, 7000),
    ("pre", "Android", "5.3", 6000, 2400),
    ("post", "iOS", "5.3", 1200, 600),
    ("post", "iOS", "5.4", 4800, 2220),
    ("post", "Android", "5.3", 2800, 1120),
    ("post", "Android", "5.4", 11200, 4060),
]

df = pd.DataFrame(
    rows,
    columns=["period", "platform", "version", "eligible", "activated"]
)
df["rate"] = df["activated"] / df["eligible"]

assert (df["eligible"] > 0).all()
assert (df["activated"] >= 0).all()
assert (df["activated"] <= df["eligible"]).all()
assert df["rate"].between(0, 1).all()

print(df)
~~~

Không đưa raw identifiers vào ví dụ này. Trong dự án thật, dùng dataset đã được phê duyệt, hạn chế trường và giữ đúng snapshot.

## 34. Python: tổng hợp pre/post và platform decomposition

~~~python
platform_rates = pd.DataFrame([
    ("pre", "iOS", 14000, 7000),
    ("pre", "Android", 6000, 2400),
    ("post", "iOS", 6000, 2820),
    ("post", "Android", 14000, 5180),
], columns=["period", "platform", "n", "y"])

platform_rates["rate"] = platform_rates["y"] / platform_rates["n"]

overall = (
    platform_rates.groupby("period")
    .agg(n=("n", "sum"), y=("y", "sum"))
)
overall["rate"] = overall["y"] / overall["n"]

pre = platform_rates.query("period == 'pre'").set_index("platform")
post = platform_rates.query("period == 'post'").set_index("platform")
pre_weights = pre["n"] / pre["n"].sum()
post_standardized = (pre_weights * post["rate"]).sum()

pre_rate = overall.loc["pre", "rate"]
post_rate = overall.loc["post", "rate"]
within_component = post_standardized - pre_rate
mix_component = post_rate - post_standardized

assert np.isclose(pre_rate, .47)
assert np.isclose(post_rate, .40)
assert np.isclose(post_standardized, .44)
assert np.isclose(within_component, -.03)
assert np.isclose(mix_component, -.04)
assert np.isclose(within_component + mix_component, -.07)

print(overall)
print({
    "standardized_post_rate": post_standardized,
    "within_platform_pp": 100 * within_component,
    "composition_pp": 100 * mix_component,
    "total_pp": 100 * (post_rate - pre_rate),
})
~~~

## 35. Python: event capture reconciliation

~~~python
events = pd.DataFrame([
    ("pre", 9400, 9212),
    ("post", 8000, 7300),
], columns=["period", "backend_activated", "matched_client_event_users"])

events["capture_rate"] = (
    events["matched_client_event_users"] / events["backend_activated"]
)
events["backend_rate"] = events["backend_activated"] / 20000
events["client_rate"] = events["matched_client_event_users"] / 20000
events["measurement_gap_pp"] = (
    events["backend_rate"] - events["client_rate"]
) * 100

assert np.isclose(events.loc[0, "capture_rate"], .98)
assert np.isclose(events.loc[1, "capture_rate"], .9125)
assert np.isclose(events.loc[0, "client_rate"], .4606)
assert np.isclose(events.loc[1, "client_rate"], .365)
assert np.isclose(
    events.loc[1, "measurement_gap_pp"]
    - events.loc[0, "measurement_gap_pp"],
    2.56,
)

print(events)
~~~

## 36. R: tái lập platform decomposition

~~~r
library(dplyr)

platform_rates <- tibble::tribble(
  ~period, ~platform, ~n, ~y,
  "pre",  "iOS",     14000, 7000,
  "pre",  "Android",  6000, 2400,
  "post", "iOS",      6000, 2820,
  "post", "Android", 14000, 5180
) |>
  mutate(rate = y/n)

overall <- platform_rates |>
  group_by(period) |>
  summarise(n = sum(n), y = sum(y), rate = y/n, .groups="drop")

pre <- filter(platform_rates, period == "pre")
post <- filter(platform_rates, period == "post")
pre_weights <- pre$n / sum(pre$n)
post_standardized <- sum(pre_weights * post$rate)

pre_rate <- filter(overall, period == "pre")$rate
post_rate <- filter(overall, period == "post")$rate
within_component <- post_standardized - pre_rate
mix_component <- post_rate - post_standardized

stopifnot(
  abs(pre_rate-.47)<1e-12,
  abs(post_rate-.40)<1e-12,
  abs(post_standardized-.44)<1e-12,
  abs(within_component-(-.03))<1e-12,
  abs(mix_component-(-.04))<1e-12
)

print(overall)
cat("Within pp:", 100*within_component, "\n")
cat("Mix pp:", 100*mix_component, "\n")
~~~

## 37. R: tái lập event capture

~~~r
events <- data.frame(
  period = c("pre", "post"),
  backend_activated = c(9400, 8000),
  matched_client_event_users = c(9212, 7300),
  eligible = c(20000, 20000)
)
events$capture_rate <- (
  events$matched_client_event_users / events$backend_activated
)
events$backend_rate <- events$backend_activated / events$eligible
events$client_rate <- events$matched_client_event_users / events$eligible
events$gap_pp <- 100*(events$backend_rate-events$client_rate)

stopifnot(
  abs(events$capture_rate[1]-.98)<1e-12,
  abs(events$capture_rate[2]-.9125)<1e-12,
  abs(events$gap_pp[2]-events$gap_pp[1]-2.56)<1e-12
)
print(events)
~~~

## 38. Đọc kết quả code đúng cách

Kết quả mong đợi:

| Đại lượng | Giá trị |
| --- | ---: |
| Backend pre | 47,0% |
| Backend post | 40,0% |
| Overall change | −7,0 pp |
| Post standardized to pre platform weights | 44,0% |
| Within-platform component | −3,0 pp |
| Composition component | −4,0 pp |
| Client capture pre | 98,0% |
| Client capture post | 91,25% |
| Dashboard event rate pre/post | 46,06% / 36,50% |
| Widening of backend/client gap | 2,56 pp |

Code tái tạo số học từ bảng tổng hợp. Nó không tự xác minh quyền sử dụng, source lineage, assignment, causal assumptions hoặc độ đúng của backend status.

## 39. Thiết kế follow-up để kiểm tra tác động của thay đổi onboarding

Nếu có thể điều khiển onboarding bằng feature flag, thiết kế phù hợp hơn là:

- Cùng app build và cùng backend eligibility.
- Randomize user mới đủ điều kiện vào flow cũ hoặc flow mới.
- Randomization trước khi user tiếp xúc onboarding.
- Stratify theo platform nếu cần cân bằng.
- Giữ assignment ổn định theo canonical user.
- ITT là primary analysis.
- Activation D7 lấy từ backend state đã audit.
- Guardrails gồm crash, support contact, permission failure và refund/cancel nếu liên quan.

Khi app version bắt buộc phải update qua store, có thể dùng rollout theo nhóm/market có holdout nếu khả thi và được duyệt. Tuy nhiên, nhóm update sớm và muộn có thể khác nhau; cần kiểm tra cách phân bổ, pre-trends và spillover.

## 40. Primary estimand cho experiment

Định nghĩa:

> ITT risk difference giữa tất cả eligible users được gán flow mới và tất cả eligible users được gán flow hiện tại, với activation D7 từ backend.

\[
\widehat{ITT}
=\widehat P(Y=1\mid Z=1)
-\widehat P(Y=1\mid Z=0).
\]

Trong đó \(Z\) là **assignment**, không phải việc user đã mở app, nhìn thấy prompt hoặc hoàn tất một bước. Phân tích exposed-only là câu hỏi khác và có thể bị selection bias.

## 41. Xác định đơn vị randomization và inference

Chọn đơn vị dựa vào cách treatment được triển khai:

- User-level nếu mỗi user có thể nhận flow độc lập.
- Household/account-level nếu nhiều user dùng chung tài khoản hoặc thiết bị.
- Market/cluster nếu thay đổi tác động đồng thời tới inventory, staff hoặc supply.

Nếu randomize theo market nhưng phân tích như user-level độc lập, standard error có thể bị đánh giá thấp. Ghi rõ:

- Randomization unit.
- Analysis unit.
- Cluster unit.
- Repeated users/identities.
- Interference/spillover risk.
- Standard-error/CI method.

## 42. Sample size, MDE và thời gian quan sát

Trước thử nghiệm, cần chốt:

1. Baseline activation rate theo platform/cohort.
2. Minimum detectable effect (MDE) có ý nghĩa kinh doanh.
3. Alpha và power mục tiêu.
4. Allocation ratio và expected eligible traffic.
5. Cluster design effect nếu randomize theo cluster.
6. Primary metric và số giả thuyết confirmatory.
7. D7 maturity cộng source latency.
8. Guardrail stop rules.

Không chọn MDE chỉ vì nó vừa với traffic hiện có. Nếu experiment không đủ power để phân biệt tác động có ý nghĩa kinh doanh, kết quả có thể là inconclusive; cần thiết kế lại hoặc kéo dài theo protocol.

## 43. Phân biệt rollback, hotfix và tiếp tục điều tra

| Tình huống | Hành động có thể cân nhắc |
| --- | --- |
| Crash/critical error tăng mạnh, ảnh hưởng người dùng | Kích hoạt incident/rollback theo safety process |
| Backend activation giảm, funnel step có regression tái hiện | Hotfix/rollback có kiểm soát và xác minh lại |
| Client event capture giảm nhưng backend behavior ổn định | Sửa instrumentation, đánh dấu dashboard metric bị ảnh hưởng |
| Aggregate giảm chủ yếu do mix shift | Điều tra acquisition/market mix và chuẩn hóa |
| Backend giảm trong cả platform, chưa có causal proof | Giữ rollout an toàn/holdout, kiểm tra product mechanism và xác nhận |
| Dữ liệu chưa mature hoặc source chưa complete | Chờ watermark; không kết luận từ cohort pending |

Safety decision có thể cần hành động trước khi causal analysis hoàn tất. Ghi rõ trigger, người phê duyệt, phạm vi và bằng chứng để không nhầm phản ứng vận hành với kết luận thống kê cuối cùng.

## 44. Root-cause matrix sau phân tích

| Giả thuyết | Bằng chứng toy | Trạng thái phù hợp | Bước kế tiếp |
| --- | --- | --- | --- |
| Platform mix giảm activation tổng | Mix effect −4 pp theo pre weights | Được hỗ trợ bởi decomposition | Tìm nguyên nhân acquisition/traffic mix |
| Activation behavior giảm within-platform | iOS và Android đều −3 pp | Tín hiệu mô tả rõ, causal attribution chưa xác định | Funnel/telemetry/holdout |
| New version gắn với rate thấp | −3,75 pp trong từng platform | Association, có selection risk | Randomized flow/rollout |
| Client event capture giảm | 98% → 91,25% | Được hỗ trợ bởi reconciliation toy | Sửa SDK/event pipeline |
| Dashboard giảm nhiều hơn backend | −9,56 pp vs −7,00 pp | Được hỗ trợ bởi hai source đã định nghĩa | Chú thích và sửa metric dashboard |
| Campaign/seasonality gây within change | Chưa có dữ liệu | Chưa kiểm tra | Kết nối calendar, comparison |

Trạng thái **supported** trong bảng chỉ áp dụng cho số liệu toy và phép tính đã mô tả. Với dự án thật, trạng thái phụ thuộc nguồn, QA, thiết kế và bằng chứng.

## 45. Kế hoạch xác minh kỹ thuật

Mobile/Data Engineering có thể tái hiện hành trình:

1. Cài bản 5.3 và 5.4 trên cùng device/OS matrix.
2. Tạo test account và bắt đầu signup.
3. Đi qua từng onboarding step theo test script.
4. Ghi backend state và client event song song.
5. So sánh payload/schema, event ID, timestamp và delivery status.
6. Kiểm tra retry, offline queue, permission denial và app restart.
7. Kiểm tra API response/error code và latency.
8. Đối soát server-side activation với dashboard pipeline.
9. Lưu build, device, OS, test run ID và evidence.

Một test pass trên một thiết bị không chứng minh mọi thiết bị hoạt động đúng. Cần coverage matrix và kiểm tra theo nhóm lỗi có liên quan.

## 46. Monitoring sau hotfix hoặc rollout

Thiết lập monitoring theo cohort đủ maturity:

| Metric | Mục đích | Grain/denominator |
| --- | --- | --- |
| Backend activation D7 | Outcome chính | Eligible mature users |
| Client event capture | Instrumentation | Backend activated users |
| Step completion | Tìm funnel regression | Eligible users/step-eligible users |
| Crash-free users | Reliability | Users có session |
| API success rate | Backend interaction | Requests theo endpoint |
| p95 onboarding latency | Performance | Eligible onboarding sessions |
| Support contact rate | Guardrail | Eligible users |
| Refund/cancel rate | Downstream guardrail | Mature eligible bookings/users |

Đặt alert thresholds dựa trên baseline, expected variation và severity; không chọn ngưỡng tùy ý sau khi nhìn kết quả. Tách operational alert khỏi confirmatory hypothesis test.

## 47. Theo dõi theo release và cohort

Dashboard điều tra nên có:

- Release/build version và rollout percentage.
- Signup cohort và D7 maturity.
- Platform/OS/device class.
- Acquisition channel.
- Backend activation rate.
- Client event capture rate.
- Funnel step completion.
- Crash/error/latency.
- Sample size và uncertainty.
- Data freshness/watermark.

Hiển thị trạng thái **pending** hoặc **provisional** khi dữ liệu chưa đủ. Một dashboard chỉ hiển thị line chart mà không có denominator, data-as-of và source status sẽ khuyến khích kết luận vội.

## 48. Quy tắc dừng và escalation

Trước rollout, Product/Engineering/Operations nên thống nhất:

- Severity nào kích hoạt incident.
- Mức crash/API error nào yêu cầu pause.
- Mức suy giảm backend activation nào yêu cầu review.
- Mức event capture nào khiến dashboard không còn đáng tin.
- Ai có quyền rollback hoặc tắt feature flag.
- Ai thông báo các nhóm liên quan.
- Điều kiện để resume rollout.

Không đợi p-value của activation D7 nếu có critical crash hoặc mất dữ liệu nghiêm trọng. Ngược lại, không rollback chỉ vì một subgroup nhỏ có rate thấp bất thường mà chưa kiểm tra sample và source, trừ khi safety policy yêu cầu.

## 49. Phân biệt kết quả phân tích và quyết định sản phẩm

Analyst cung cấp:

- Dữ liệu và nguồn.
- Metric/estimand.
- Estimate và uncertainty.
- Kiểm tra chất lượng.
- Các giả thuyết được hỗ trợ/yếu đi/chưa kiểm tra.
- Giới hạn và đề xuất kiểm tra tiếp.

Decision owner chịu trách nhiệm:

- Chọn rollback/hotfix/holdout/continue.
- Chấp nhận rủi ro trong thẩm quyền.
- Cân nhắc chi phí, trải nghiệm và roadmap.
- Ghi điều kiện, owner và review date.

Không viết “data quyết định rollback”. Dữ liệu hỗ trợ quyết định; người có thẩm quyền chịu trách nhiệm hành động.

## 50. Executive summary mẫu

> **Phát hiện:** Backend activation D7 trong cohort tổng hợp giảm từ **47,0% xuống 40,0% (−7,0 pp)** sau release. Khoảng Wald 95% minh họa là **[−7,97; −6,03] pp** dưới giả định user độc lập và nguồn ổn định.
>
> **Phân rã:** Platform mix chuyển từ 70% iOS/30% Android sang 30%/70%. Chuẩn hóa post về pre weights cho rate 44,0%, tương ứng within-platform component −3,0 pp và composition component −4,0 pp. Cả iOS và Android đều giảm 3 pp.
>
> **Phiên bản và đo lường:** Trong post cohort, version 5.4 có rate thấp hơn 5.3 **3,75 pp** trong từng platform, nhưng exposure không randomize nên đây là association. Client event capture giảm **98,0% xuống 91,25%**, khiến dashboard client rate giảm **9,56 pp**, nhiều hơn backend metric **7,0 pp**.
>
> **Kết luận:** Có tín hiệu giảm hành vi backend trong dữ liệu toy, có thay đổi platform mix và có thêm vấn đề instrumentation. Chưa đủ bằng chứng để quy toàn bộ within-platform decline cho app update.
>
> **Khuyến nghị:** Sửa/reconcile client event pipeline; kiểm tra funnel, crash, API và campaign; dùng feature-flag randomized holdout cho thay đổi onboarding nếu khả thi. Chỉ mở rộng sau khi backend activation, guardrails và source quality được xác nhận trên cohort mature.

## 51. Limitations phải nêu trong báo cáo

- Pre/post không phải randomized comparison.
- Version exposure có thể liên quan tới device, OS, engagement và intent.
- Platform decomposition phụ thuộc reference weights.
- Client event capture chỉ được so với backend state theo định nghĩa toy.
- Acquisition, campaign và seasonality chưa được đưa vào số liệu chính.
- Wald CI giả định user-level independent observations.
- Funnel milestones cần authoritative source và grain audit.
- Không có dữ liệu retention/LTV dài hạn.
- Kết quả toy không đại diện cho hiệu ứng rollout thực tế.

Không bỏ limitations chỉ vì chúng làm khuyến nghị kém dứt khoát. Chúng xác định chính xác bước nào cần làm tiếp.

## 52. Data governance và privacy

Dự án chỉ cần:

- Pseudonymous user key trong môi trường được phê duyệt để nối cohort/outcome.
- Signup time, platform, version và activation state.
- Client event indicator phục vụ reconciliation.
- Aggregate technical telemetry.

Không cần:

- Tên, email, số điện thoại.
- Địa chỉ nhà hoặc GPS chính xác.
- Nội dung support thô nếu chỉ đo contact rate.
- Credentials, device advertising IDs ngoài mục đích được phê duyệt.

Ghi source owner, purpose, access, snapshot, retention và người nhận report. Segment nhỏ theo market/device cần disclosure review trước khi chia sẻ.

## 53. Deliverables của dự án

| Artifact | Nội dung tối thiểu | Người review |
| --- | --- | --- |
| Project charter | Business question, scope, owner, decision | Product owner |
| Metric contract | Activation definition, denominator, window, source | Product/Data |
| Source register | Owner, grain, snapshot, permission, quality | Data steward |
| Data QA report | Maturity, duplicates, late events, schema diff | Data Engineering |
| Analysis notebook/script | Cohort, decomposition, CI, reconciliation | Method reviewer |
| Funnel/telemetry report | Step rates, crash, API, latency | Mobile Engineering |
| Hypothesis matrix | Evidence, status, next test | Analyst + stakeholders |
| Decision memo | Findings, limitations, recommendation, owner | Decision owner |
| Monitoring plan | Metric, threshold, cadence, escalation | Product/Operations |

Mỗi artifact cần ID/version và liên kết tới snapshot/run tương ứng. Không để một slide cuối cùng là nơi duy nhất chứa toàn bộ logic.

## 54. Project timeline mẫu

| Giai đoạn | Công việc | Exit criteria |
| --- | --- | --- |
| Ngày 1 | Scope, metric contract, stakeholder interviews | Metric và decision rõ |
| Ngày 2 | Source/permission/maturity audit | Source đủ điều kiện phân tích |
| Ngày 3 | Cohort reconstruction và overall pre/post | Counts đối soát |
| Ngày 4 | Platform/version/acquisition decomposition | Mix và within effects |
| Ngày 5 | Event reconciliation, funnel, telemetry | Measurement gap và failure points |
| Ngày 6 | Alternative explanations và validation design | Hypothesis matrix |
| Ngày 7 | Decision memo và monitoring plan | Owner phê duyệt bước tiếp theo |

Timeline chỉ là ví dụ. Nếu source access, D7 maturity hoặc incident review cần lâu hơn, không rút ngắn bằng cách bỏ quality gates.

## 55. Bảng kết quả cuối cần trình bày

Một readout dễ review có thể gồm:

| Kết quả | Estimate | Uncertainty/qualification |
| --- | ---: | --- |
| Backend activation pre/post | 47% / 40% | Cohort comparison, not causal |
| Backend change | −7 pp | Wald 95% CI [−7,97; −6,03] pp under independence |
| Standardized post rate | 44% | Uses pre-period platform weights |
| Within-platform component | −3 pp | Descriptive decomposition |
| Platform mix component | −4 pp | Depends on reference weights |
| New vs old version within platform | −3,75 pp | Observational association |
| Client event capture | 98% / 91,25% | Backend/client reconciliation |
| Dashboard client-rate change | −9,56 pp | Includes instrumentation gap |
| Backend/client gap widening | 2,56 pp | Measurement difference |
| Follow-up | Randomized flow/holdout | Requires power, guardrails and approval |

Đừng đặt mọi con số lên cùng một dòng “impact” nếu chúng đo các khái niệm khác nhau. Phân biệt behavior, mix, measurement và causal estimate.

## 56. Bài tập độc lập: activation giảm ở một release khác

Một nhóm khác phát hiện activation D7 giảm sau khi triển khai flow onboarding mới. Họ chuẩn hóa backend outcome và thu được dữ liệu tổng hợp sau:

### 56.1. Cohort trước thay đổi

| Platform | Eligible users | Activated D7 | Rate |
| --- | ---: | ---: | ---: |
| iOS | 6.000 | 3.000 | 50,0% |
| Android | 4.000 | 1.200 | 30,0% |
| **Tổng** | **10.000** | **4.200** | **42,0%** |

### 56.2. Cohort sau thay đổi

| Platform | Eligible users | Activated D7 | Rate |
| --- | ---: | ---: | ---: |
| iOS | 4.000 | 1.880 | 47,0% |
| Android | 6.000 | 1.980 | 33,0% |
| **Tổng** | **10.000** | **3.860** | **38,6%** |

### 56.3. Client event reconciliation

| Period | Backend activated users | Backend-activated users with matching client event |
| --- | ---: | ---: |
| Pre | 4.200 | 4.074 |
| Post | 3.860 | 3.474 |

Giả định:

- Tất cả user đã đủ D7 maturity.
- Backend activation definition không đổi.
- Các platform là mutually exclusive.
- Client events có thể thiếu; backend state là source chính.
- Không có thông tin randomization của app version.
- Các bảng trên là aggregate toy data, không có identifier cá nhân.

### 56.4. Câu hỏi tự giải

1. Tính backend overall activation rate và pp change.
2. Tính platform shares pre/post.
3. Tính post rate nếu dùng pre-period platform weights.
4. Phân rã overall change thành within-platform và composition components.
5. Tính client event capture rate pre/post.
6. Tính dashboard client activation rate pre/post và change.
7. Tính mức widening của backend/client measurement gap.
8. Viết ít nhất bốn giả thuyết cạnh tranh.
9. Nêu vì sao so sánh post version hoặc before–after chưa chứng minh causal effect.
10. Đề xuất một follow-up experiment hoặc rollout holdout.
11. Viết executive summary 4–6 câu có findings, limitations và next step.

## 57. Đáp án: overall và platform decomposition

Pre:

\[
p_{\mathrm{pre}}=4200/10000=42{,}0\%.
\]

Post:

\[
p_{\mathrm{post}}=3860/10000=38{,}6\%.
\]

\[
\boxed{\Delta_{\mathrm{overall}}=38{,}6\%-42{,}0\%
=-3{,}4\ \mathrm{pp}.}
\]

Platform weights:

- Pre: iOS \(6000/10000=60\%\), Android 40%.
- Post: iOS \(4000/10000=40\%\), Android 60%.

Chuẩn hóa post theo pre weights:

\[
p_{\mathrm{post,std}}=0{,}6(0{,}47)+0{,}4(0{,}33)
=0{,}414=41{,}4\%.
\]

Within-platform component:

\[
41{,}4\%-42{,}0\%=\boxed{-0{,}6\ \mathrm{pp}}.
\]

Composition component:

\[
38{,}6\%-41{,}4\%=\boxed{-2{,}8\ \mathrm{pp}}.
\]

Tổng:

\[
-0{,}6-2{,}8=\boxed{-3{,}4\ \mathrm{pp}}.
\]

Trong decomposition này, thay đổi platform mix đóng góp phần lớn mức giảm quan sát. Nó không giải thích vì sao platform mix thay đổi và không tự loại trừ các yếu tố khác.

## 58. Đáp án: event capture và dashboard gap

Capture pre:

\[
4074/4200=\boxed{97{,}0\%}.
\]

Capture post:

\[
3474/3860=\boxed{90{,}0\%}.
\]

Dashboard rate pre:

\[
4074/10000=\boxed{40{,}74\%}.
\]

Dashboard rate post:

\[
3474/10000=\boxed{34{,}74\%}.
\]

Dashboard change:

\[
34{,}74\%-40{,}74\%=\boxed{-6{,}0\ \mathrm{pp}}.
\]

Backend/client gap:

- Pre: \(42{,}0-40{,}74=1{,}26\) pp.
- Post: \(38{,}6-34{,}74=3{,}86\) pp.
- Widening: \(3{,}86-1{,}26=\boxed{2{,}60\ \mathrm{pp}}\).

Dashboard giảm 6 pp trong khi backend rate giảm 3,4 pp; phần chênh 2,6 pp tương ứng với widening của measurement gap trong dữ liệu toy.

## 59. Đáp án: giả thuyết và thiết kế tiếp theo

Các giả thuyết cạnh tranh:

- Platform mix đổi sang nhóm có baseline thấp hơn.
- Flow mới làm giảm completion trong một hoặc cả hai platform.
- Client event delivery/capture giảm sau SDK update.
- Acquisition channel/campaign mix thay đổi.
- Cohort chưa mature hoặc late backend events chưa complete.
- OS/device/network errors tăng.
- Metric definition hoặc query filter thay đổi.

Follow-up:

1. Audit metric contract, backend lifecycle và event schema.
2. Reconcile client events với backend state theo version/platform.
3. Kiểm tra crash, API, latency và step-level funnel.
4. Nếu có thể, randomize onboarding flow bằng feature flag trong cùng build.
5. Khóa primary D7 outcome, MDE, sample size, guardrails và stopping rule.
6. Phân tích ITT theo assignment, giữ cohort maturity và source QA.
7. Báo tất cả subgroup đã định trước; exploratory groups cần confirmation.

## 60. Mẫu executive summary cho bài tập

> “Backend activation D7 giảm từ **42,0% xuống 38,6% (−3,4 pp)**. Platform mix đổi từ 60% iOS/40% Android sang 40%/60%; chuẩn hóa post về pre weights cho rate 41,4%, nên decomposition phân bổ −0,6 pp cho within-platform change và −2,8 pp cho composition. Client event capture giảm từ 97% xuống 90%, khiến dashboard rate giảm 6,0 pp, nhiều hơn backend metric; measurement gap rộng thêm 2,6 pp. Các kết quả là so sánh mô tả và reconciliation, chưa chứng minh flow mới gây ra within-platform decline. Cần audit SDK/funnel, xác minh acquisition mix và chạy randomized holdout nếu khả thi trước khi quyết định rollout.”

## 61. Python: tính CI cho overall difference

Với hai cohort độc lập, có thể tái tạo Wald interval minh họa:

~~~python
from math import sqrt

p_pre = 9400 / 20000
p_post = 8000 / 20000
n_pre = n_post = 20000

diff = p_post - p_pre
se = sqrt(
    p_pre * (1-p_pre) / n_pre
    + p_post * (1-p_post) / n_post
)
ci_low = diff - 1.96 * se
ci_high = diff + 1.96 * se

assert abs(diff - (-0.07)) < 1e-12
assert abs(se - 0.004945199692631229) < 1e-12
assert abs(ci_low - (-0.07969259139755716)) < 1e-12
assert abs(ci_high - (-0.06030740860244274)) < 1e-12

print({
    "difference_pp": 100 * diff,
    "wald_95_ci_pp": [100 * ci_low, 100 * ci_high],
})
~~~

Đây là CI cho chênh lệch hai tỷ lệ độc lập. Nếu cohort có clustering, repeated users, weighting, non-independent sampling hoặc design phức tạp, phải dùng inference phù hợp. Dù CI rất hẹp, before–after vẫn không chứng minh nguyên nhân.

## 62. Mẫu methodology card cho dự án

~~~yaml
analysis_id: "APP-ACTIVATION-INVESTIGATION"
question: "Why did new-user activation D7 decline after app update?"
analysis_type: "descriptive_diagnostic_then_validation"
population: "eligible new canonical users"
unit: "canonical_user"
primary_metric:
  id: "new_user_activation_rate_d7"
  version: "v1"
  numerator: "users with backend-confirmed core activation in D7"
  denominator: "eligible users with mature D7"
  time_origin: "signup_at"
  window: "7x24h"
primary_source: "backend_activation_state"
diagnostic_sources:
  - "client_activation_events"
  - "release_telemetry"
  - "acquisition_campaign_calendar"
comparisons:
  - "pre_vs_post"
  - "platform_stratified"
  - "version_association_within_platform"
decomposition:
  reference_period: "pre"
  weights: "pre-period platform shares"
causal_limit:
  - "before-after is not randomized"
  - "version exposure may be selected"
validation_plan:
  - "source and instrumentation reconciliation"
  - "funnel and telemetry review"
  - "randomized feature-flag holdout if feasible"
data:
  snapshot_id: "approved-snapshot-id"
  as_of: "YYYY-MM-DDTHH:MM:SSZ"
  schema_version: "v1"
review:
  analyst: "assigned-analyst"
  method_reviewer: "assigned-reviewer"
  decision_owner: "assigned-product-owner"
~~~

Mẫu này là khung học tập. Thay các placeholder bằng snapshot, owner và approval thực tế; không điền dữ liệu cá nhân hoặc credentials.

## 63. Decision log mẫu

| Trường | Ví dụ |
| --- | --- |
| Decision ID | DEC-ACT-001 |
| Question | Có rollback flow mới ngay không? |
| Evidence version | Activation investigation v1 |
| Findings | Backend D7 −7 pp; platform mix −4 pp component; within −3 pp; client capture giảm |
| Unresolved | Campaign/seasonality, release selection, technical mechanism |
| Options | Rollback, hotfix instrumentation, holdout, continue monitoring |
| Decision owner | Product owner được phân công |
| Decision | Chờ technical QA; sửa event pipeline; giữ rollout có kiểm soát |
| Conditions | Không có critical crash; backend metric tiếp tục được theo dõi |
| Review date | Ngày được thống nhất |

Đây là ví dụ cách ghi, không phải một quyết định vận hành thực tế. Decision owner phải xác nhận và chịu trách nhiệm cho quyết định thật.

## 64. Checklist nghiệm thu dự án

### Metric và population

- [ ] Activation definition được chốt trước khi so sánh?
- [ ] Unit là canonical user và grain được kiểm tra?
- [ ] D7 maturity và watermark đầy đủ?
- [ ] Pending/unknown không bị tính thành zero?
- [ ] Pre/post có cùng eligibility và metric contract?

### Source và instrumentation

- [ ] Backend source được xác minh là source of truth cho outcome?
- [ ] Client event capture được reconcile riêng?
- [ ] Event schema, SDK, status mapping và query diff được review?
- [ ] Duplicate, identity stitching, late events và timezone được kiểm tra?
- [ ] Snapshot/as-of/version được ghi?

### Analysis

- [ ] Overall counts/rates và uncertainty được báo?
- [ ] Platform/acquisition mix được kiểm tra?
- [ ] Reference weights và decomposition formula được ghi?
- [ ] Version comparison được gắn nhãn association khi không randomize?
- [ ] Funnel và telemetry có denominator rõ?
- [ ] Alternative explanations và limitations được ghi?

### Validation và quyết định

- [ ] Có primary estimand và follow-up design?
- [ ] Randomization/holdout unit phù hợp?
- [ ] Sample size, MDE, power, maturity và guardrails được xác định?
- [ ] Có owner, rollback/hotfix authority và escalation path?
- [ ] Decision log và monitoring plan được bàn giao?

## 65. Những lỗi thường gặp trong dự án này

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| So sánh signup tuần gần nhất chưa đủ D7 | Post rate thấp giả | Mature cohort + watermark |
| Dùng client event làm outcome duy nhất | Instrumentation lỗi bị hiểu là behavior | Backend reconciliation |
| So version mới với version cũ mà không xét selection | Association bị gọi là causal | Randomized rollout/holdout |
| Chỉ nhìn aggregate rate | Bỏ qua composition shift | Platform/channel decomposition |
| Đổi reference weights sau khi thấy kết quả | Decomposition khó diễn giải | Khóa reference population |
| Đếm event thay vì user | Duplicate làm méo funnel | User-level dedup và grain tests |
| Dùng date release làm exposure | Misclassification do store adoption trễ | First-seen version/assignment log |
| Coi crash/error count là rate | Denominator thay đổi | Chuẩn hóa per session/request/user |
| Bỏ campaign/seasonality | Attribution sai cho release | Calendar và comparison cohort |
| Báo CI hẹp như causal proof | Bỏ qua confounding | Tách uncertainty khỏi identification |
| Rollback theo subgroup nhỏ | Overreact với noise | Sample/source/safety review |
| Không ghi quyết định và owner | Không rõ ai chịu trách nhiệm | Decision log/RACI |

## 66. Câu hỏi tự đánh giá

1. Vì sao user signup chưa đủ D7 không được tính là chưa activation?
2. Vì sao backend activation state và client activation event phải được theo dõi riêng?
3. Trong ví dụ chính, platform mix component là bao nhiêu pp và được tính với weights nào?
4. Vì sao version 5.4 có rate thấp hơn 5.3 không chứng minh update gây giảm?
5. Nếu event capture giảm nhưng backend activation ổn định, dashboard nên được diễn giải thế nào?
6. Khi nào feature-flag randomized holdout phù hợp hơn so sánh pre/post?
7. Vì sao cần ITT và không chỉ phân tích người đã mở app?
8. Những guardrails nào cần theo dõi cùng activation?
9. Điều gì khiến một CI hẹp vẫn không đủ cho causal conclusion?
10. Ai chịu trách nhiệm quyết định rollback hoặc tiếp tục rollout?

## 67. Đáp án ngắn để tự đối chiếu

1. Outcome chưa mature; chưa có đủ cửa sổ để quan sát activation.
2. Backend đo trạng thái hành vi; client event đo telemetry có thể bị mất do instrumentation.
3. −4 pp theo chuẩn hóa post về pre weights 70% iOS/30% Android.
4. Người giữ version cũ và người cập nhật có thể khác nhau; exposure không randomize.
5. Báo riêng backend outcome và client capture; đánh dấu dashboard event metric bị thiếu coverage.
6. Khi flow có thể được gán độc lập cho eligible users và có thể giữ nhóm đối chứng.
7. Assignment là treatment definition; exposed-only có post-treatment selection.
8. Crash, API success, latency, permission failures, support contacts và downstream cancellations/refunds tùy bối cảnh.
9. CI chỉ đo sampling uncertainty theo model; không loại confounding, selection hoặc measurement bias.
10. Decision owner được tổ chức phân quyền; analyst cung cấp evidence và limitations.

## 68. Kết luận

Điều tra tỷ lệ kích hoạt giảm sau cập nhật ứng dụng cần tách ít nhất ba lớp:

\[
\boxed{
\text{Behavior}
\quad+\quad
\text{Population mix}
\quad+\quad
\text{Measurement}.
}
\]

Trong dữ liệu tổng hợp của dự án, backend activation giảm **7 pp**. Decomposition theo platform weights trước release phân bổ **−3 pp** cho within-platform change và **−4 pp** cho composition shift. Client event capture giảm từ **98% xuống 91,25%**, khiến dashboard event metric giảm mạnh hơn backend metric **2,56 pp**. Phiên bản mới có rate thấp hơn phiên bản cũ, nhưng dữ liệu quan sát không đủ để quy kết nhân quả.

**Ghi nhớ:** **Trước khi hỏi “bản cập nhật có làm activation giảm không?”, hãy xác minh người dùng nào được tính, họ đã đủ thời gian quan sát chưa, outcome được đo từ nguồn nào và thành phần cohort có thay đổi không.** Chỉ sau khi metric, source và population đã được kiểm tra, hãy đánh giá cơ chế sản phẩm và thiết kế một phép xác nhận có nhóm đối chứng. Khi đó khuyến nghị rollback, hotfix hoặc tiếp tục rollout mới có căn cứ và có thể chịu trách nhiệm.

## 69. Nếu không thể randomize: difference-in-differences

Khi rollout theo market hoặc nhóm thời gian khác nhau, có thể cân nhắc DiD nếu có comparison group đáng tin:

\[
\widehat{DiD}
=(Y_{T,post}-Y_{T,pre})
-(Y_{C,post}-Y_{C,pre}).
\]

Các điều kiện cần xem xét:

- **Parallel trends:** nếu không có treatment, outcome của treatment và comparison group sẽ có xu hướng song song.
- **No anticipation:** nhóm không thay đổi hành vi trước ngày treatment vì biết rollout sắp tới.
- **No spillover:** treatment không ảnh hưởng đáng kể tới comparison group.
- **No differential concurrent shock:** không có thay đổi đồng thời chỉ ảnh hưởng một nhóm.
- **Stable measurement/composition:** metric và population được định nghĩa nhất quán.
- **Sufficient pre-periods:** có đủ dữ liệu trước để đánh giá xu hướng, không chỉ một điểm.

Với rollout nhiều thời điểm, cần phương pháp phù hợp với staggered adoption và heterogeneous treatment effects; không áp dụng một two-way fixed effects coefficient máy móc trong mọi tình huống. Event-study leads/placebo dates giúp kiểm tra một số dấu hiệu, nhưng không chứng minh parallel trends.

## 70. Bàn giao dự án để người khác tiếp tục

Gói bàn giao cuối cùng nên chứa:

1. Project brief và decision question.
2. Metric contract cùng version.
3. Source register, data dictionary và snapshot/as-of.
4. Query/script revision và môi trường chạy.
5. Data-quality report và event reconciliation.
6. Bảng pre/post, segment và decomposition.
7. Hypothesis matrix với trạng thái evidence.
8. Experiment/DiD plan và assumptions.
9. Decision memo, guardrails, monitoring và escalation owner.
10. Open issues, next review date và điều kiện cập nhật.

Người nhận phải có thể xác định **con số nào được tạo từ snapshot nào, theo định nghĩa nào và có thể thay đổi khi source backfill hay không**. Không bàn giao raw identifiers hoặc file export vượt quyền.

## 71. Tiêu chí hoàn thành dự án

Dự án điều tra được xem là đủ để đưa ra một decision review khi:

- Metric và population được định nghĩa và xác minh.
- Cohort maturity và source completeness đạt yêu cầu.
- Backend behavior và client instrumentation được tách riêng.
- Platform/acquisition composition được xem xét.
- Funnel/technical diagnostics có denominator và source.
- Các giả thuyết cạnh tranh được ghi cùng evidence.
- Causal limits và follow-up design được nêu.
- Recommendation có owner, conditions và review date.

Nếu chưa đạt một tiêu chí trọng yếu, trạng thái phải là **in progress / inconclusive**, không tự đánh dấu complete chỉ vì đã có một con số cuối.
