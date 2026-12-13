# Đo thời gian nhận phản hồi và thời gian xử lý vấn đề

Continuous inspection tạo giá trị khi kết quả kiểm tra đến với lập trình viên đủ sớm để họ hiểu và sửa vấn đề trong đúng ngữ cảnh công việc. Một scanner phát hiện lỗi rất chính xác nhưng chỉ trả kết quả sau nhiều giờ hoặc sau khi code đã được merge sẽ làm tăng chi phí sửa và khiến feedback khó sử dụng. Tương tự, một finding được hiển thị ngay trong pull request nhưng không có owner, hướng dẫn hoặc quy trình xử lý có thể tồn tại lâu mà không được giải quyết.

Hai chỉ số giúp quan sát vòng phản hồi này là **thời gian nhận phản hồi (time to feedback)** và **thời gian xử lý vấn đề (time to resolution)**. Time to feedback đo khoảng thời gian từ một mốc làm việc đã xác định đến khi người thực hiện nhận được kết quả kiểm tra có thể hành động. Time to resolution đo thời gian từ khi một vấn đề được xác nhận hoặc ghi nhận theo quy tắc đã thống nhất đến khi việc sửa được xác minh và đóng đúng cách.

Hai chỉ số có liên quan nhưng trả lời hai câu hỏi khác nhau: nhóm có phát hiện và thông báo vấn đề nhanh không; và nhóm có đưa vấn đề tới trạng thái được xử lý đáng tin cậy nhanh không. Không nên gộp chúng thành một con số duy nhất, vì một pipeline có thể phản hồi nhanh nhưng backlog xử lý chậm, hoặc nhóm có thể xử lý issue nhanh nhưng phải chờ CI rất lâu mới biết có vấn đề.

## 1. Định nghĩa hai chỉ số chính

### Time to feedback — thời gian nhận phản hồi

Time to feedback là thời gian trôi qua từ một sự kiện bắt đầu được chọn đến khi feedback có ý nghĩa đầu tiên được tạo và hiển thị cho người cần hành động.

Trong continuous inspection, có thể chọn một trong các mốc bắt đầu sau:

- Commit được push lên remote.
- Pull request được mở hoặc cập nhật.
- CI job bắt đầu chạy.
- Một lần phân tích được yêu cầu thủ công.

Mốc kết thúc cũng cần được định nghĩa rõ:

- Scanner hoàn tất và report đã được tạo.
- Report được nhập thành công vào nền tảng chất lượng.
- Finding hoặc gate result đã hiển thị trong PR/IDE/dashboard.
- Người phát triển nhận được thông báo có thể hành động.

Với trải nghiệm developer, mốc có ý nghĩa thường là lúc kết quả đã sẵn sàng và người thực hiện có thể xem được, không chỉ là lúc scanner process kết thúc. Nếu scanner chạy xong nhưng report upload thất bại hoặc PR annotation chưa xuất hiện, feedback chưa thực sự đến nơi.

Một định nghĩa thường dùng cho PR:

\[
T_{feedback} = t_{first\ actionable\ feedback} - t_{PR\ update}
\]

Trong đó `first actionable feedback` là kết quả kiểm tra đầu tiên đủ thông tin để developer xác định có vấn đề, vị trí và bước tiếp theo. Nếu đo từ commit push thay vì PR update, cần ghi rõ để các nhóm không so sánh hai metric có mốc bắt đầu khác nhau.

### Time to resolution — thời gian xử lý vấn đề

Time to resolution là thời gian từ mốc bắt đầu vòng đời của một finding đến khi finding được xác minh là đã xử lý theo tiêu chí đã định.

Mốc bắt đầu có thể là:

- Finding được tạo lần đầu bởi scanner.
- Finding được nhập thành công và hiển thị cho owner.
- Finding được triage và xác nhận là vấn đề thật.
- Issue được tạo trong hệ thống quản lý công việc.

Mốc kết thúc có thể là:

- Commit sửa lỗi được merge.
- Scanner chạy lại và không còn phát hiện vấn đề.
- Reviewer xác nhận remediation và issue chuyển sang trạng thái resolved.
- Exception được chấp nhận có kiểm soát, nếu tổ chức định nghĩa đó là một resolution riêng.

Để đo thời gian khắc phục kỹ thuật, nên ưu tiên mốc kết thúc có bằng chứng như phân tích lại thành công và finding được xác nhận fixed. Việc chỉ đổi trạng thái issue thành `Done` không chứng minh lỗi đã được sửa. Nếu exception hoặc false positive được chấp nhận, cần báo cáo riêng thay vì gộp vào số finding đã khắc phục.

Một định nghĩa cho finding đã xác nhận:

\[
T_{resolution} = t_{verified\ fixed} - t_{confirmed\ finding}
\]

Mốc `confirmed finding` giúp tránh tính cả thời gian chờ review một cảnh báo chưa được xác minh. Tuy nhiên, nếu muốn đo toàn bộ thời gian từ khi công cụ phát hiện đến khi nhóm kết thúc xử lý, hãy dùng `first seen` làm mốc bắt đầu và đặt tên metric tương ứng, ví dụ `time from first seen to closure`.

## 2. Không dùng một định nghĩa mơ hồ cho mọi nhóm

Các nhóm có thể gọi cùng một metric là time to feedback nhưng bắt đầu và kết thúc ở những sự kiện khác nhau. Điều đó làm số liệu không thể so sánh.

| Metric | Mốc bắt đầu | Mốc kết thúc | Câu hỏi |
|---|---|---|---|
| Commit-to-feedback | Commit được push | Kết quả actionable xuất hiện | Developer chờ bao lâu sau khi push? |
| PR-to-feedback | PR được mở/cập nhật | Finding hoặc gate result hiển thị | PR nhận phản hồi ban đầu nhanh thế nào? |
| CI analysis duration | Analysis job bắt đầu | Scanner hoàn tất | Công cụ phân tích mất bao lâu? |
| Report delivery latency | Report được tạo | Report nhập và hiển thị thành công | Kết quả có đến được consumer không? |
| Finding triage time | Finding first seen | Finding được xác nhận/phân loại | Nhóm mất bao lâu để hiểu cảnh báo? |
| Time to resolution | Finding được xác nhận | Fix được xác minh | Vấn đề được xử lý trong bao lâu? |
| Active remediation time | Bắt đầu công việc sửa | Hoàn tất công việc sửa | Thời gian thực sự dành cho remediation là bao nhiêu? |

Các metric trên không thay thế nhau. Ví dụ, CI analysis duration có thể là 4 phút, nhưng report delivery latency thêm 3 phút và developer chỉ nhận được kết quả sau 7 phút. Nếu chỉ đo scanner runtime, nhóm sẽ đánh giá thấp thời gian feedback thực tế.

Hãy viết định nghĩa metric thành hợp đồng dữ liệu: tên, sự kiện bắt đầu, sự kiện kết thúc, timezone, cách xử lý pause/reopen, phạm vi, đơn vị và quy tắc loại trừ. Đưa định nghĩa này vào dashboard hoặc tài liệu metric để người đọc biết số liệu đang biểu thị điều gì.

## 3. Phân rã thời gian nhận feedback

Time to feedback có thể được chia thành các giai đoạn để tìm bottleneck:

1. **Queue time:** thời gian chờ runner hoặc worker khả dụng.
2. **Checkout/setup time:** thời gian lấy source, khôi phục cache và chuẩn bị toolchain.
3. **Build/test time:** thời gian biên dịch hoặc chạy test prerequisite.
4. **Analysis time:** thời gian scanner/analyzer xử lý source và binaries.
5. **Report generation time:** thời gian tạo SARIF, XML hoặc report khác.
6. **Import/delivery time:** thời gian upload, parse, mapping và hiển thị kết quả.
7. **Notification delay:** thời gian từ lúc kết quả sẵn sàng đến khi developer nhận thông báo, nếu có.

Có thể biểu diễn:

\[
T_{feedback} = T_{queue} + T_{setup} + T_{build/test} + T_{analysis} + T_{report/import} + T_{notification}
\]

Đây là phép phân rã vận hành. Một số giai đoạn có thể chạy song song, nên không phải lúc nào tổng thời lượng từng job cũng bằng elapsed time của toàn bộ pipeline. Khi các job song song, cần đo critical path hoặc timestamp sự kiện end-to-end thay vì cộng thời lượng từng job.

### Ví dụ

Một PR được cập nhật lúc 10:00. Kết quả quality check hiển thị lúc 10:08:

| Giai đoạn | Thời gian |
|---|---:|
| Queue runner | 1 phút 30 giây |
| Checkout và setup | 45 giây |
| Build prerequisite | 2 phút |
| Static analysis | 2 phút 15 giây |
| Upload/import report | 1 phút |
| Thời gian end-to-end | 8 phút |

Nếu chỉ tối ưu analyzer từ 2 phút 15 giây xuống 1 phút, end-to-end có thể chỉ giảm 1 phút 15 giây. Nếu queue thường xuyên mất 5 phút vào giờ cao điểm, tăng năng lực runner có thể đem lại tác động lớn hơn.

## 4. Phân rã thời gian xử lý vấn đề

Time to resolution cũng cần được phân rã. Một issue có thể tồn tại 10 ngày nhưng nhóm chỉ dành vài giờ để sửa; phần còn lại là thời gian chờ ưu tiên, owner, review, release hoặc xác minh.

Các giai đoạn gợi ý:

- **Detection-to-triage:** từ first seen đến khi finding được xác nhận và phân loại.
- **Triage-to-assignment:** từ xác nhận đến khi có owner.
- **Assignment-to-start:** từ lúc được giao đến khi công việc sửa thực sự bắt đầu.
- **Active remediation:** thời gian làm việc trên thay đổi sửa lỗi.
- **Review/validation wait:** thời gian chờ review, CI, test hoặc môi trường xác minh.
- **Deployment/verification wait:** thời gian chờ release/deploy hoặc scanner chạy lại.

Tổng elapsed time có thể được mô tả:

\[
T_{resolution} = t_{verified\ fixed} - t_{confirmed\ finding}
\]

Trong báo cáo vận hành, có thể phân tách elapsed time thành active time và waiting time nếu hệ thống có sự kiện đáng tin cậy. Không nên suy ra active time từ thời gian issue ở trạng thái `In Progress`, vì trạng thái đó có thể bị để mở trong lúc người thực hiện làm việc khác.

### Ví dụ xử lý finding

Một finding security được xác nhận vào thứ Hai lúc 09:00 và được xác minh fixed vào thứ Năm lúc 15:00. Elapsed time theo giờ lịch là 78 giờ. Timeline:

| Sự kiện | Thời điểm | Khoảng thời gian từ sự kiện trước |
|---|---|---:|
| Finding confirmed | Thứ Hai 09:00 | — |
| Owner assigned | Thứ Hai 13:00 | 4 giờ |
| Work started | Thứ Ba 09:00 | 20 giờ |
| Fix PR opened | Thứ Tư 11:00 | 26 giờ |
| Review approved | Thứ Năm 10:00 | 23 giờ |
| CI + rescan verified | Thứ Năm 15:00 | 5 giờ |

Tổng elapsed time là 78 giờ. Nếu chỉ nhìn active work log, nhóm có thể ghi nhận 12 giờ làm việc. Cả hai con số có ích nhưng đo hai điều khác nhau. Không được gọi 12 giờ là time to resolution nếu metric được định nghĩa theo elapsed time.

## 5. Chọn mốc bắt đầu và kết thúc cho từng loại finding

Không phải finding nào cũng có cùng workflow. Một rule style có thể được sửa ngay trong PR; một vulnerability có thể cần security review và release; một debt item kiến trúc có thể kéo dài qua nhiều milestone.

| Loại vấn đề | Mốc bắt đầu gợi ý | Mốc kết thúc gợi ý |
|---|---|---|
| Finding mới trên PR | Finding được tạo/hiển thị lần đầu | Fix được xác minh trong PR hoặc scan sau merge theo policy |
| Bug đã xác nhận | Thời điểm triage xác nhận bug | Regression test và kiểm tra lại xác nhận fixed |
| Vulnerability | Thời điểm được xác nhận/đưa vào remediation SLA | Fix hoặc mitigation được xác minh theo security policy |
| False positive | Thời điểm finding được review | Quyết định false positive được phê duyệt và ghi audit |
| Accepted risk | Thời điểm yêu cầu chấp nhận rủi ro | Quyết định được phê duyệt; theo dõi expiry/review riêng |
| Technical debt item | Thời điểm debt item được chấp nhận vào backlog | Acceptance criteria của debt item đạt và được review |
| Legacy finding | First seen tại baseline hoặc ngày baseline được chốt | Finding được xác minh fixed hoặc exception được quản lý |

Đối với finding từ scanner, nên giữ cả `first_seen_at`, `confirmed_at`, `assigned_at`, `fix_submitted_at`, `verified_fixed_at` và `closed_at` nếu hệ thống có thể cung cấp. Nhờ đó, nhóm có thể tính nhiều giai đoạn mà không phải thay đổi ý nghĩa metric sau này.

## 6. Chọn đơn vị đo và phạm vi cohort

Time metrics có thể được tổng hợp theo nhiều đơn vị:

- PR hoặc commit: đo feedback loop của thay đổi.
- Finding: đo thời gian xử lý một cảnh báo cụ thể.
- Canonical finding: tránh tính một vấn đề nhiều lần khi nhiều scanner cùng phát hiện.
- Debt item: đo thời gian xử lý một khoản nợ có nhiều finding/evidence.
- Repository/module/team: phân tích bottleneck ở cấp hệ thống.
- Severity/category: so sánh theo mức độ và loại vấn đề.

Khi nhiều scanner tạo source finding cho cùng một vấn đề, nên dùng canonical finding để đo time to resolution của vấn đề. Raw source records vẫn hữu ích để đo thời gian import hoặc độ trễ giữa các scanner, nhưng không nên đếm mỗi source record như một issue độc lập.

### Cohort phải có định nghĩa rõ

Một cohort là tập đối tượng có cùng tiêu chí đưa vào phân tích, ví dụ:

- Tất cả finding mới được tạo trong một tháng.
- Tất cả PR của một repository trong một quý.
- Finding security mức High/Critical được xác nhận trong một giai đoạn.
- Finding thuộc new code trên một nhánh release.
- Debt item được mở bởi một nhóm trong một chu kỳ.

Không so sánh cohort khác nhau mà không giải thích khác biệt về severity, loại công việc, độ lớn PR, module hoặc chính sách release. Một nhóm xử lý nhiều vulnerability nghiêm trọng không thể so trực tiếp với nhóm xử lý phần lớn style warning.

## 7. Dùng median và percentile thay vì chỉ dùng average

Thời gian xử lý thường có phân phối lệch: nhiều finding được sửa nhanh, một số finding chờ rất lâu. Average dễ bị kéo lên bởi vài trường hợp ngoại lệ và không mô tả trải nghiệm điển hình.

Nên theo dõi:

- **Median (P50):** một nửa đối tượng có thời gian nhỏ hơn hoặc bằng giá trị này.
- **P75:** 75% đối tượng được xử lý trong khoảng thời gian này hoặc ít hơn.
- **P90/P95:** phản ánh phần đuôi chậm, hữu ích để phát hiện issue bị mắc kẹt.
- **Average:** có thể dùng bổ sung cho tổng chi phí hoặc xu hướng, nhưng không nên là chỉ số duy nhất.

Ví dụ, 10 finding có time to resolution (ngày) là:

`0.5, 1, 1, 2, 2, 3, 3, 4, 12, 40`

Average là 6.85 ngày, trong khi median nằm quanh 2.5 ngày. Hai finding kéo dài 12 và 40 ngày làm average tăng mạnh. Nhìn thêm P90 sẽ giúp thấy nhóm có một đuôi backlog kéo dài cần điều tra.

### Theo dõi cả số lượng mẫu

Percentile của 3 finding không ổn định và có thể gây hiểu lầm. Dashboard nên hiển thị `n` cùng metric, ví dụ `P50 = 2.5 ngày (n=10)`. Với cohort nhỏ, ghi rõ giới hạn hoặc gộp thời gian dài hơn.

## 8. Xử lý finding chưa được giải quyết

Một lỗi phổ biến là chỉ tính time to resolution cho finding đã đóng. Nếu các issue khó nhất vẫn đang mở, báo cáo sẽ bỏ qua chúng và tạo cảm giác thời gian xử lý đang tốt hơn thực tế. Đây là thiên lệch do chỉ quan sát các trường hợp đã hoàn tất.

Nên báo cáo song song:

- Time to resolution của cohort đã resolved.
- Tuổi (age) của finding còn mở tại thời điểm báo cáo.
- Số finding vượt SLA hoặc ngưỡng tuổi.
- Số finding chưa có owner.
- Số finding đang chờ exception, review hoặc môi trường xác minh.
- Tỷ lệ reopen sau khi đã đóng.

Với phân tích thống kê sâu, có thể dùng phương pháp survival analysis để xử lý dữ liệu right-censored: finding vẫn mở khi kết thúc observation window. Nếu chưa có công cụ thống kê phù hợp, tối thiểu phải hiển thị open age riêng và không coi finding đang mở như đã resolved.

### Ví dụ

Trong tháng có 50 finding được xác nhận. 35 finding đã resolved, 15 finding vẫn mở. Nếu chỉ báo cáo median trên 35 finding đã đóng, nhóm có thể bỏ qua 15 vấn đề lâu nhất. Báo cáo nên thể hiện cả median/P90 của nhóm đã đóng, tuổi của 15 finding mở và số lượng vượt SLA.

## 9. Phân biệt elapsed time, business time và active time

Một issue được tạo vào tối thứ Sáu và xử lý vào sáng thứ Hai có elapsed time khoảng 60 giờ, nhưng chỉ đi qua một phần giờ làm việc. Tùy mục tiêu, có thể đo:

- **Calendar elapsed time:** thời gian liên tục giữa hai timestamp.
- **Business time:** thời gian nằm trong lịch làm việc, có thể loại trừ cuối tuần/ngày nghỉ.
- **Active work time:** thời gian thực tế dành cho công việc, chỉ đáng tin khi có time tracking hoặc event chuyên biệt.

Không có loại nào luôn đúng hơn. SLA bảo mật có thể tính theo giờ lịch; capacity planning có thể quan tâm business time; phân tích effort có thể dùng active work log. Cần ghi rõ metric sử dụng loại thời gian nào.

### Quy tắc pause

Một số trạng thái có thể tạm dừng đồng hồ theo policy, ví dụ:

- Chờ thông tin từ vendor.
- Chờ cửa sổ release được phê duyệt.
- Chờ thay đổi từ team khác.
- Finding được chấp nhận tạm thời và đang chờ đánh giá lại.

Không nên pause tùy tiện chỉ để đạt SLA. Nếu có pause, lưu `paused_at`, `resumed_at`, lý do, người thay đổi và policy. Báo cáo cả elapsed time thô và adjusted time nếu tổ chức thực sự cần loại trừ thời gian chờ.

## 10. Mô hình sự kiện để đo đáng tin cậy

Muốn tính time metrics nhất quán, cần thu thập event có định danh và timestamp rõ ràng.

### Event cho feedback loop

- `commit_pushed`
- `pull_request_opened`
- `pull_request_synchronized`
- `ci_job_queued`
- `ci_job_started`
- `analysis_started`
- `analysis_completed`
- `report_published`
- `finding_visible`
- `developer_notified`

### Event cho resolution loop

- `finding_first_seen`
- `finding_confirmed`
- `finding_triaged`
- `finding_assigned`
- `remediation_started`
- `fix_submitted`
- `fix_merged`
- `verification_started`
- `finding_verified_fixed`
- `finding_closed`
- `finding_reopened`
- `exception_requested`
- `exception_approved`

Không phải hệ thống nào cũng phát ra mọi event. Hãy bắt đầu từ những event có thể lấy được đáng tin cậy, ghi rõ event còn thiếu và tránh giả lập timestamp từ dữ liệu không tương đương.

### Ví dụ event record

```json
{
  "event_id": "evt-8f12",
  "event_type": "finding_verified_fixed",
  "occurred_at": "2026-12-13T15:00:00Z",
  "repository": "payment-service",
  "commit_sha": "<commit-sha>",
  "finding_id": "CF-2026-00182",
  "inspection_run_id": "quality-run-1042",
  "actor_type": "automation",
  "source": "quality-platform"
}
```

Đây là ví dụ schema nội bộ. Timestamp nên được lưu ở UTC hoặc dạng có timezone; dashboard có thể hiển thị theo múi giờ địa phương. `event_id` cần ổn định để loại trùng khi webhook được gửi lại.

## 11. Nguồn dữ liệu thường dùng

Các hệ thống trong quy trình phát triển có thể cung cấp từng phần timeline:

| Nguồn | Event hoặc dữ liệu | Metric có thể tính |
|---|---|---|
| Git provider | Push, commit, PR opened/updated/merged | Commit-to-feedback, PR-to-feedback, PR cycle context |
| CI platform | Queue, job start/end, retry, status | Queue time, CI duration, pipeline latency |
| Scanner/quality platform | Analysis start/end, finding first seen, report published | Analysis duration, report delivery latency, finding age |
| Issue tracker | Created, triaged, assigned, status transition, resolved/reopened | Triage time, assignment delay, time to resolution |
| Code review | Review requested, first review, changes requested, approved | Review wait, review cycle time |
| Deployment system | Release/deploy/rollback events | Time from merge to production verification |
| Time tracking (nếu có) | Work log hoặc effort entry | Active remediation time |

Không nên giả định timestamp trong issue tracker là thời điểm scanner phát hiện. Có thể có độ trễ giữa first seen, import, tạo ticket và triage. Nếu hệ thống chỉ có issue creation time, đặt tên metric phù hợp như `issue-created-to-resolved`, không gọi là `first-seen-to-fixed`.

## 12. Gắn kết quả với đúng PR, finding và commit

Để tính thời gian chính xác, cần liên kết event qua định danh ổn định:

- Repository/project ID.
- Commit SHA và branch/ref.
- Pull request ID và iteration/update number.
- CI workflow/run/job ID.
- Inspection run ID và report ID.
- Source finding ID và canonical finding ID.
- Issue/ticket ID.
- Module/service ID và owner.

Nếu không có liên kết, nhóm có thể nhầm finding từ lần chạy cũ với kết quả của commit mới. Với PR được cập nhật nhiều lần, cần xác định metric tính từ lần push đầu, lần push tạo finding hay lần cập nhật cuối cùng trước khi feedback đến.

### Nhiều finding trong một PR

Một PR có thể tạo nhiều finding ở cùng thời điểm. Có thể đo:

- Time to first feedback: thời gian đến finding đầu tiên có thể hành động.
- Time to complete feedback: thời gian đến khi toàn bộ bước kiểm tra bắt buộc đã có kết quả.
- Feedback coverage: tỷ lệ PR nhận đủ kết quả bắt buộc.

Không lấy finding đầu tiên làm đại diện cho việc toàn bộ pipeline đã hoàn tất. Một scanner nhanh có thể trả kết quả sớm trong khi security scan hoặc integration check vẫn đang chạy.

## 13. Tính metric bằng timestamp

### Time to first actionable feedback

Với mỗi PR `p`:

\[
TTF_p = t_{first\ actionable\ result,p} - t_{PR\ update,p}
\]

Tổng hợp theo cohort PR bằng median, P75 và P90. Có thể tính riêng theo loại feedback: build failure, unit test, static analysis, security scan hoặc Quality Gate.

### Time to resolution

Với mỗi canonical finding `f` đã xác nhận:

\[
TTR_f = t_{verified\ fixed,f} - t_{confirmed,f}
\]

Nếu policy bắt đầu từ first seen, thay `t_confirmed` bằng `t_first_seen` và đặt tên rõ. Nếu finding được reopen, có thể đo cả:

- First-cycle resolution: từ lần xác nhận đầu đến lần fixed đầu.
- Final resolution: từ lần xác nhận đầu đến lần fixed cuối cùng sau reopen.
- Reopen rate: tỷ lệ finding đã đóng nhưng xuất hiện lại hoặc được mở lại.

### Tỷ lệ đáp ứng mục tiêu

Nếu nhóm đặt mục tiêu feedback trong 10 phút:

\[
Feedback\ SLA\ Rate = \frac{PR\ có\ feedback\ trong\ 10\ phút}{PR\ đủ\ điều\ kiện} \times 100\%
\]

Tương tự, có thể tính tỷ lệ finding được xác minh fixed trong SLA theo severity. Luôn công bố mẫu số và quy tắc loại trừ.

## 14. Ví dụ tính time to feedback và time to resolution

Giả sử một nhóm theo dõi 4 PR và 4 finding trong cùng tuần.

### Time to feedback

| PR | PR update | Feedback actionable | Thời gian |
|---|---|---|---:|
| PR-101 | 09:00 | 09:06 | 6 phút |
| PR-102 | 10:00 | 10:18 | 18 phút |
| PR-103 | 13:00 | 13:08 | 8 phút |
| PR-104 | 15:00 | 15:05 | 5 phút |

Các giá trị được sắp xếp: `5, 6, 8, 18` phút. Median là 7 phút; P90 sẽ cho biết ảnh hưởng của PR chậm nhất. Với mục tiêu 10 phút, 3/4 PR đạt, tương đương 75% trong cohort nhỏ này.

### Time to resolution

| Finding | Confirmed | Verified fixed | Elapsed |
|---|---|---|---:|
| F-1 | Thứ Hai 09:00 | Thứ Hai 15:00 | 6 giờ |
| F-2 | Thứ Hai 10:00 | Thứ Ba 10:00 | 24 giờ |
| F-3 | Thứ Ba 09:00 | Thứ Sáu 09:00 | 72 giờ |
| F-4 | Thứ Hai 11:00 | Vẫn mở | 5 ngày tuổi tại thời điểm báo cáo |

Không đưa F-4 vào nhóm resolved để tính TTR, nhưng phải báo cáo tuổi 5 ngày của nó. Nếu chỉ nhìn 3 finding đã đóng, nhóm có thể bỏ qua issue còn tồn tại lâu hơn các issue khác.

## 15. Phân tầng theo severity và loại vấn đề

Time to resolution nên được phân tầng vì các loại finding có workflow và mức độ khẩn cấp khác nhau.

Ví dụ cohort:

- Security Critical/High.
- Reliability/Bug.
- Maintainability/Code smell.
- Coverage/test gap.
- Duplication/complexity.
- Legacy debt item.

Không nên đặt cùng SLA cho mọi finding. Một vulnerability nghiêm trọng có thể cần phản hồi ngay và mitigation nhanh; một debt item kiến trúc cần design review và có thể triển khai qua nhiều release.

Khi so sánh team hoặc module, cần kiểm soát severity mix. Một nhóm có nhiều finding phức tạp sẽ có TTR dài hơn một nhóm chỉ nhận style warning. Hãy báo cáo median/P90 theo category hoặc severity, đồng thời hiển thị phân bố và số mẫu.

## 16. Phân biệt finding mới và legacy

Finding trên new code và finding đã tồn tại trong legacy code có thể có quy trình khác nhau:

- **New finding:** phát hiện từ thay đổi mới; thường có thể gắn với PR và tác giả/owner của thay đổi.
- **Legacy finding:** đã tồn tại tại baseline; có thể cần triage, ownership và kế hoạch trả nợ riêng.
- **Reintroduced finding:** đã từng được xác minh fixed nhưng xuất hiện lại.

Time to resolution của new finding có thể tính từ PR feedback hoặc confirmation. Với legacy finding, mốc bắt đầu có thể là first seen lịch sử hoặc ngày finding được xác nhận trong baseline. Không so sánh hai nhóm nếu mốc bắt đầu khác nhau mà không ghi rõ.

Đối với legacy backlog, có thể theo dõi:

- Age của finding từ first seen.
- Thời gian từ khi được triage đến khi có owner.
- Thời gian từ khi được đưa vào kế hoạch đến khi resolved.
- Số finding quá hạn theo severity.
- Tỷ lệ finding được xử lý khi nhóm chạm vào vùng mã liên quan.

## 17. Xử lý duplicate, false positive và exception

Nhiều scanner có thể phát hiện cùng một vấn đề. Nếu mỗi source record được tính như một issue, TTR và backlog sẽ bị phóng đại. Nên dùng canonical finding cho thời gian xử lý vấn đề, đồng thời giữ source records để đo độ trễ ingest của từng scanner.

Các trạng thái cần phân biệt:

- **Fixed:** đã sửa và xác minh bằng lần phân tích phù hợp.
- **False positive:** detector không phản ánh vấn đề trong ngữ cảnh; thời gian review/triage nên đo riêng.
- **Accepted risk:** vấn đề có thật nhưng được chấp nhận có thẩm quyền; không tính như remediation thành công.
- **Suppressed:** finding bị ẩn theo scope; suppression không chứng minh vấn đề đã biến mất.
- **Won't fix:** quyết định không sửa sau review; báo cáo riêng theo lý do.
- **Reopened:** finding xuất hiện lại hoặc remediation không giữ được kết quả.

Nếu mục tiêu là đo khả năng xử lý cảnh báo từ đầu đến cuối, có thể đo `time to disposition` gồm fixed, false positive, accepted risk và won't fix. Nhưng cần tách từng loại kết quả để tránh việc đóng ticket nhanh làm đẹp TTR dù rủi ro vẫn còn.

## 18. Tìm bottleneck từ hai metric

Kết hợp time to feedback và time to resolution giúp phân loại vấn đề vận hành:

| Time to feedback | Time to resolution | Dấu hiệu có thể có | Hướng điều tra |
|---|---|---|---|
| Nhanh | Nhanh | Vòng phản hồi và remediation vận hành tốt | Duy trì chất lượng và theo dõi độ ổn định |
| Chậm | Nhanh sau khi nhận | Pipeline/runner/report delivery là bottleneck | Queue, build, scanner, import và notification |
| Nhanh | Chậm | Developer biết vấn đề sớm nhưng backlog/ownership/remediation chậm | Triage, owner, ưu tiên, review và release wait |
| Chậm | Chậm | Cả feedback pipeline và xử lý issue đều có vấn đề | Kiểm tra end-to-end, scope, ownership và năng lực nhóm |

Đây là ma trận định hướng điều tra, không phải kết luận nguyên nhân. Ví dụ, TTR dài có thể do issue phức tạp hoặc cần chờ thay đổi từ vendor, không nhất thiết do nhóm làm việc chậm.

### Phân tích theo stage

Nếu time to feedback tăng:

- Xem queue time và runner saturation.
- Xem build/test prerequisite có bị lặp không.
- Xem scanner runtime và phân tích incremental.
- Xem report import, API rate limit và annotation delivery.
- Xem thời điểm peak load và phân bổ job.

Nếu time to resolution tăng:

- Xem thời gian finding chưa có owner.
- Xem backlog theo severity và tuổi.
- Xem review wait, dependency team và release window.
- Xem tỷ lệ reopen hoặc fix không đạt acceptance criteria.
- Xem remediation guidance có đủ rõ và finding có được xác nhận đúng không.

## 19. Thiết kế dashboard hữu ích

Dashboard nên hiển thị cả xu hướng, phân bố và chất lượng dữ liệu.

Các panel gợi ý:

1. Time to first actionable feedback: median, P75, P90 theo tuần.
2. Feedback SLA rate theo repository và loại check.
3. Pipeline stage breakdown: queue, build, analysis, import và notification.
4. Time to resolution theo severity/category và cohort.
5. Open finding age: median/P90 và số finding vượt SLA.
6. Tỷ lệ finding chưa có owner hoặc đang chờ triage.
7. Reopen rate và tỷ lệ resolution theo fixed/false positive/accepted risk.
8. Số mẫu, report completeness và tỷ lệ CI/scan failure.

### Luôn hiển thị định nghĩa và mẫu số

Một thẻ dashboard nên cho biết:

- Mốc bắt đầu và kết thúc.
- Khoảng thời gian/cohort.
- Đơn vị giờ lịch hay giờ làm việc.
- Số mẫu và cách xử lý finding đang mở.
- Bộ lọc severity, module, branch và finding type.
- Phiên bản định nghĩa metric nếu đã thay đổi.

Không so sánh chart khi bộ lọc hoặc định nghĩa đã đổi mà không đánh dấu annotation. Nếu time to feedback giảm vì nhóm bỏ một scanner bắt buộc khỏi pipeline, đó không phải cải thiện chất lượng dịch vụ.

## 20. Chất lượng dữ liệu và sai số đo

Time metrics chỉ đáng tin khi event timestamp và liên kết định danh đúng.

### Timestamp

- Lưu timestamp có timezone hoặc UTC.
- Đồng bộ clock giữa CI, scanner, issue tracker và Git provider.
- Ưu tiên timestamp sự kiện do hệ thống phát ra, không dùng thời điểm người dùng xem dashboard.
- Phân biệt event time với ingestion time; webhook có thể đến muộn.
- Xử lý event trùng bằng event ID/idempotency key.

### Event thiếu hoặc sai thứ tự

Webhook có thể đến sai thứ tự hoặc retry. Một `finding_closed` có thể được nhận trước `finding_verified_fixed`. Cần lưu event time, ingestion time và xử lý state transition theo timestamp/sequence có kiểm soát. Không tính TTR âm hoặc tự sửa timestamp để phù hợp biểu đồ.

### Định danh không nhất quán

PR ID, commit SHA, report ID và finding ID cần liên kết được. Khi scanner thay fingerprint, nên dùng canonical identity hoặc mapping để giữ continuity. Nếu không thể ghép finding cũ và mới, ghi nhận giới hạn thay vì tính một finding thành hai issue độc lập.

### Missing data

Nếu thiếu `first_seen_at` hoặc `verified_fixed_at`, metric tương ứng phải là unknown/not available. Không thay timestamp thiếu bằng thời điểm import hiện tại trừ khi metric được đặt tên rõ là import-to-action.

## 21. Tránh biến time metrics thành KPI cá nhân

Thời gian nhận phản hồi và xử lý vấn đề chịu ảnh hưởng của nhiều yếu tố: runner capacity, độ phức tạp, severity, phụ thuộc nhóm khác, release schedule, review availability và chất lượng detector. Dùng một con số để xếp hạng cá nhân sẽ tạo động lực sai.

Các hành vi có thể xuất hiện khi tối ưu metric sai cách:

- Đóng ticket trước khi scanner xác minh.
- Đánh dấu false positive để dừng đồng hồ.
- Chia một issue thành nhiều issue nhỏ để cải thiện thời gian đóng.
- Không ghi finding khó hoặc không tạo ticket.
- Tắt scanner chậm để giảm time to feedback.
- Chọn mốc bắt đầu muộn hơn để làm TTR ngắn đi.
- Chuyển issue sang trạng thái chờ mà không có lý do thực tế.

Để giảm gaming:

- Dùng metric ở cấp hệ thống/nhóm và phục vụ cải tiến quy trình.
- Giữ audit trail cho trạng thái và timestamp.
- Báo cáo fixed, false positive, accepted risk và won't fix riêng.
- Hiển thị open age cùng resolved TTR.
- Giữ danh sách scanner bắt buộc và report completeness.
- Review mẫu finding và kết quả đóng issue.
- Không dùng metric thời gian làm chỉ tiêu đánh giá cá nhân đơn lẻ.

## 22. Đặt mục tiêu cải tiến có ý nghĩa

Mục tiêu nên dựa trên baseline thực tế và bottleneck đã xác định. Ví dụ:

- Giảm P90 PR-to-actionable-feedback từ 25 phút xuống dưới 15 phút trong hai tháng.
- Đạt 90% PR nhận đủ kết quả scanner bắt buộc trong 12 phút.
- Giảm median finding triage time từ 2 ngày xuống 1 ngày.
- Giảm P90 time to resolution cho High severity finding từ 14 ngày xuống 7 ngày.
- Giảm số finding mở quá SLA mà không tăng tỷ lệ false positive hoặc accepted risk.

Các mục tiêu này chỉ là ví dụ. Trước khi cam kết, kiểm tra số mẫu, phân bố, nguồn dữ liệu và khả năng thay đổi pipeline. Mục tiêu phải có guardrail: scanner completeness, accuracy, reopen rate và trạng thái issue.

### Cải thiện feedback latency

- Tách job nhanh (lint/static checks) khỏi job dài hơn khi policy cho phép.
- Chạy phân tích incremental hoặc cache an toàn.
- Tối ưu runner queue và concurrency.
- Tránh build lại cùng artifact không cần thiết.
- Song song hóa các check độc lập.
- Cải thiện report upload/import và PR annotation.
- Hiển thị kết quả sớm nhưng đánh dấu rõ check nào còn đang chạy.

### Cải thiện time to resolution

- Triage theo severity và risk.
- Gán owner ngay khi finding được xác nhận.
- Cung cấp rule rationale, ví dụ và remediation guidance.
- Liên kết finding trùng thành canonical issue để tránh xử lý lặp.
- Tạo quick fix an toàn cho rule phù hợp.
- Giảm review wait và làm rõ acceptance criteria.
- Tự động chạy lại scanner sau khi fix để xác minh.
- Xem lại finding lâu ngày và phụ thuộc ngoài nhóm.

## 23. Ví dụ lập kế hoạch cải thiện

Một nhóm đo trong bốn tuần và thấy:

| Metric | Baseline | Quan sát |
|---|---:|---|
| PR-to-first-feedback P50 | 8 phút | Tốt ở đa số PR |
| PR-to-first-feedback P90 | 31 phút | Queue tăng vào giờ cao điểm |
| Finding triage P50 | 1.5 ngày | Owner thường được gán sau daily triage |
| TTR P50 (High) | 3 ngày | Đạt mục tiêu nội bộ |
| TTR P90 (High) | 18 ngày | Một số issue chờ vendor/release |
| Open High findings quá SLA | 7 | 4 issue chưa có owner rõ |

Nhóm có thể chia kế hoạch:

1. Tối ưu runner pool và queue cho P90 feedback latency.
2. Gán owner tự động theo module/path và kiểm tra assignment ngay khi finding được xác nhận.
3. Tạo escalation cho High finding chưa có owner sau một khoảng thời gian.
4. Phân loại issue chờ vendor/release riêng để hiển thị waiting reason và không làm mất elapsed time.
5. Review các issue P90 lâu nhất để xác định remediation guidance hoặc dependency đang thiếu.
6. Đo lại trong cùng cohort definition và kiểm tra scanner completeness/reopen rate.

Nhóm không nên chỉ tối ưu median nếu P90 và open age vẫn tăng. Mục tiêu là giảm thời gian chờ thực tế và làm cho finding được xử lý đúng, không phải làm đẹp một thống kê.

## 24. Mẫu định nghĩa metric

Có thể lưu một metric contract như sau:

```yaml
metric:
  id: pr_time_to_actionable_feedback
  name: "PR time to actionable feedback"
  start_event: pull_request_synchronized
  end_event: first_required_check_result_visible
  unit: minutes
  clock: calendar_elapsed
  cohort: pull_requests_with_required_checks
  aggregation:
    - median
    - p75
    - p90
  exclusions:
    - draft_pull_requests
    - canceled_before_required_checks_started
  required_dimensions:
    - repository
    - branch
    - check_type
    - runner_pool
  data_quality:
    require_start_and_end_events: true
    report_missing_events_separately: true
```

Đây là schema minh họa. Tổ chức cần định nghĩa rõ `first_required_check_result_visible`, các check nào là required và cách xử lý PR được mở ở trạng thái draft rồi mới chuyển sang ready.

## 25. Những sai lầm thường gặp

1. **Không thống nhất mốc bắt đầu/kết thúc:** mỗi dashboard tính một kiểu.
2. **Dùng scanner runtime thay cho time to feedback:** bỏ qua queue, import và notification.
3. **Dùng ticket close time thay cho verified fix:** trạng thái đóng không chứng minh issue đã được sửa.
4. **Chỉ đo issue đã đóng:** bỏ qua finding đang mở lâu nhất.
5. **Chỉ dùng average:** vài trường hợp kéo dài che mất trải nghiệm điển hình.
6. **Không phân tầng severity/category:** so sánh công việc có độ khó khác nhau.
7. **Đếm source finding trùng nhau:** làm phóng đại số issue và TTR.
8. **Không tách false positive/accepted risk:** đóng nhanh bị hiểu nhầm là remediation.
9. **Trộn giờ lịch và giờ làm việc:** SLA không thể giải thích.
10. **Không xử lý reopen:** lần sửa không bền vẫn được tính là hoàn tất.
11. **Timestamp thiếu hoặc sai thứ tự:** tạo duration âm hoặc sai lệch.
12. **Dùng metric để xếp hạng cá nhân:** khuyến khích đóng ticket sớm và tắt check chậm.
13. **Tối ưu median mà bỏ qua P90/open age:** các vấn đề khó tiếp tục mắc kẹt.
14. **Đạt mục tiêu bằng cách bỏ scanner:** feedback nhanh hơn nhưng độ phủ giảm.

## 26. Checklist triển khai đo lường

### Định nghĩa

- [ ] Time to feedback có start event và end event cụ thể.
- [ ] Time to resolution phân biệt first seen, confirmed và verified fixed.
- [ ] Calendar, business và active time được phân biệt.
- [ ] Quy tắc pause, reopen, false positive và exception được ghi rõ.
- [ ] Cohort, scope và đơn vị đo được định nghĩa.

### Dữ liệu

- [ ] Event có ID, timestamp, source và repository/PR/finding linkage.
- [ ] Timestamp có timezone và hệ thống đồng bộ clock.
- [ ] Webhook retry/duplicate được xử lý idempotent.
- [ ] Finding nhiều scanner được liên kết bằng canonical identity khi phù hợp.
- [ ] Missing event và import failure được hiển thị riêng.
- [ ] Có thể truy ngược metric về event/report gốc.

### Báo cáo

- [ ] Hiển thị median, P75/P90 và sample size.
- [ ] Báo cáo resolved TTR cùng open finding age.
- [ ] Phân tầng theo severity, category, module và repository.
- [ ] Tách fixed, false positive, accepted risk, won't fix và reopened.
- [ ] Pipeline stage breakdown giúp tìm bottleneck.
- [ ] Metric definition và cohort filters được công bố.

### Cải tiến

- [ ] Mục tiêu dựa trên baseline và bottleneck đã xác minh.
- [ ] Guardrail giữ scanner completeness và detection quality.
- [ ] Không dùng thời gian xử lý làm KPI cá nhân đơn lẻ.
- [ ] Theo dõi P90, open age và reopen rate để tránh gaming.
- [ ] Review định kỳ các issue lâu nhất và nguyên nhân chờ.

## 27. Nguyên tắc thực hành

- Đo time to feedback tại thời điểm kết quả actionable thực sự hiển thị cho developer.
- Phân biệt pipeline duration, report delivery latency và end-to-end feedback latency.
- Đo time to resolution từ mốc finding được xác nhận đến khi fix được xác minh.
- Giữ các mốc first seen, confirmed, assigned, fix submitted, verified fixed và closed nếu có.
- Dùng canonical finding để tránh đếm trùng issue từ nhiều scanner.
- Báo cáo median/P75/P90 cùng sample size; hiển thị open age và finding vượt SLA.
- Phân tầng theo severity, category, new/legacy và module.
- Phân biệt elapsed, business và active time; ghi rõ quy tắc pause.
- Liên kết event với PR, commit, CI run, report, finding và issue ID.
- Dùng hai metric để tìm bottleneck và cải thiện quy trình, không xếp hạng cá nhân.
- Giữ guardrail về scanner completeness, false positive, reopen và chất lượng remediation.

Time to feedback cho biết hệ thống đưa thông tin chất lượng đến developer nhanh đến đâu; time to resolution cho biết vấn đề được xử lý và xác minh trong bao lâu. Khi định nghĩa mốc sự kiện nhất quán, lưu timestamp có thể truy nguyên, phân biệt thời gian chờ với thời gian làm việc và báo cáo cả issue đã đóng lẫn issue còn mở, nhóm có thể tìm đúng bottleneck. Các metric này hữu ích nhất khi được dùng để cải thiện pipeline, triage, ownership và remediation, đồng thời giữ nguyên chất lượng phát hiện và bằng chứng xác minh.
