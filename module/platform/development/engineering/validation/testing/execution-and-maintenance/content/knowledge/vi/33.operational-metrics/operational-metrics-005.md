# Thời gian triage, thời gian sửa test và thời gian xác nhận lỗi

Trong vận hành kiểm thử, một test failure xuất hiện không có nghĩa là nhóm đã hiểu lỗi, sửa được test hoặc xác nhận được defect sản phẩm. Ba giai đoạn này có nhịp độ và điểm kết thúc khác nhau. Nếu chỉ đo tổng thời gian từ lúc pipeline đỏ đến lúc pipeline xanh, nhóm sẽ không biết thời gian bị tiêu tốn ở khâu phân loại, chờ người xử lý, sửa test hay xác minh defect.

Ba chỉ số cần theo dõi riêng là **thời gian triage**, **thời gian sửa test** và **thời gian xác nhận lỗi**. Chúng giúp đánh giá tốc độ phản ứng của quy trình, tìm nơi công việc bị chờ, phân biệt test defect với product defect và cải thiện chất lượng bằng bằng chứng. Muốn so sánh có ý nghĩa, trước tiên phải định nghĩa rõ sự kiện bắt đầu, sự kiện kết thúc, cách xử lý trạng thái chờ và mẫu số của từng chỉ số.

## 1. Ba đồng hồ đo ba câu hỏi khác nhau

| Chỉ số | Câu hỏi vận hành | Khoảng thời gian cần đo |
|---|---|---|
| Thời gian triage (time to triage) | Từ khi failure được phát hiện đến khi nhóm phân loại và quyết định bước tiếp theo mất bao lâu? | Failure detected → triage completed |
| Thời gian sửa test (test repair time) | Từ khi vấn đề test được chấp nhận xử lý đến khi bản sửa được xác minh ổn định mất bao lâu? | Test debt/defect ready → fix verified |
| Thời gian xác nhận lỗi (defect confirmation time) | Từ khi nhận báo cáo có đủ thông tin đến khi xác nhận hoặc bác bỏ defect mất bao lâu? | Valid defect report → confirmed/rejected |

Ba đồng hồ có thể liên quan nhưng không nên gộp thành một metric. Một failure có thể được triage nhanh, sau đó xác định là product defect và được xác nhận trong thời gian ngắn, nhưng việc sửa test harness để tái hiện ổn định lại kéo dài nhiều ngày. Trường hợp khác, test có thể được sửa nhanh nhưng defect báo cáo ban đầu cần nhiều thời gian để xác nhận vì chỉ xuất hiện trên một phiên bản hoặc một loại dữ liệu.

Cần thống nhất định nghĩa trong nhóm trước khi đưa số liệu lên dashboard. Nếu mỗi team tự chọn mốc bắt đầu/kết thúc, so sánh giữa các team sẽ không đáng tin.

## 2. Thời gian triage là gì?

Triage là quá trình tiếp nhận failure, kiểm tra bằng chứng ban đầu, phân loại nguyên nhân khả dĩ, xác định mức độ ảnh hưởng, gán owner và quyết định bước xử lý tiếp theo.

Đối với failure từ CI, có thể định nghĩa:

```text
triage_time = triage_completed_at - failure_detected_at
```

**Bắt đầu:** thời điểm hệ thống ghi nhận failure đầu tiên của test hoặc quality check trong một Test Run. Dùng timestamp của event gốc, không dùng thời điểm người trực tình cờ mở dashboard.

**Kết thúc:** thời điểm có đủ các trường tối thiểu:
- Failure được phân loại sơ bộ: product defect, test defect, environment/infrastructure, flaky/unknown hoặc duplicate.
- Mức độ ưu tiên/severity ban đầu được xác định.
- Owner hoặc nhóm chịu trách nhiệm được gán.
- Next action được ghi nhận, ví dụ reproduce, sửa test, kiểm tra dependency hoặc mở defect.
- Evidence và Test Run ID được liên kết.

Chỉ chuyển trạng thái sang “triaged” khi các thông tin trên có thể được review. Việc chỉ assign một ticket mà chưa phân loại không nên được tính là triage hoàn tất.

### 2.1. Phân biệt thời gian tiếp nhận và thời gian triage

Có thể theo dõi thêm hai mốc:
- **Time to acknowledge:** từ failure detected đến khi người phụ trách xác nhận đã tiếp nhận.
- **Time to triage:** từ failure detected đến khi có phân loại, owner và next action.

Time to acknowledge hữu ích cho trực CI hoặc support rotation. Time to triage đo chất lượng phân loại và điều phối. Nếu chỉ theo dõi thời gian phản hồi đầu tiên, nhóm có thể phản hồi nhanh nhưng vẫn để failure không được hiểu rõ trong nhiều giờ.

### 2.2. Các bước triage thường gặp

1. Xác nhận failure thuộc đúng test/run và không phải report bị thiếu.
2. Đọc assertion, exception, stack trace và log gần nhất.
3. Kiểm tra first-attempt result, retry và test history.
4. Đối chiếu source revision, seed, order, worker và environment.
5. Phân loại nguyên nhân sơ bộ.
6. Đánh giá impact và urgency.
7. Gán owner, liên kết issue và ghi next action.
8. Đánh dấu triage complete với timestamp.

Không cần chờ tìm ra root cause mới được hoàn tất triage. Triage có thể kết thúc bằng trạng thái “unknown, cần thu thêm evidence” nếu owner và bước điều tra tiếp theo đã rõ. Root cause analysis là công việc tiếp theo và có thể có đồng hồ riêng.

## 3. Thời gian sửa test là gì?

Thời gian sửa test đo khoảng thời gian cần để xử lý một vấn đề nằm trong test code, fixture, test data, test harness hoặc cấu hình kiểm thử và xác minh rằng thay đổi đã đạt mục tiêu.

Một định nghĩa cycle-time phù hợp cho backlog:

```text
test_repair_time = fix_verified_at - ready_for_work_at
```

**Bắt đầu:** thời điểm debt/defect của test đã được triage, có scope đủ rõ và được đưa vào trạng thái ready for work. Dùng mốc này để tính cả thời gian chờ trong backlog, vì thời gian chờ cũng ảnh hưởng tới khả năng duy trì test suite.

**Kết thúc:** thời điểm bản sửa đã được merge hoặc tích hợp theo quy trình, test chạy với điều kiện mục tiêu và acceptance criteria được xác minh. Với flaky test, chỉ một lần pass thường không đủ; cần protocol repeated-run hoặc tập điều kiện phù hợp với lịch sử failure.

Các hạng mục có thể được tính:
- Sửa assertion sai hoặc thiếu.
- Cô lập fixture/test data.
- Sửa race condition hoặc synchronization.
- Thay sleep cố định bằng wait condition có deadline.
- Cập nhật test do API/schema thay đổi.
- Sửa test harness, plugin hoặc test discovery.
- Cải thiện log/evidence để test failure có thể phân tích.

Không tính việc sửa product code thành test repair time. Nếu một work item chứa cả product fix và test fix, tách subtask hoặc ghi hai workstream để số liệu không trộn lẫn.

### 3.1. Tách lead time, active work time và verification time

Một chỉ số tổng không cho biết phần nào làm công việc kéo dài. Nên ghi thêm:
- **Queue time:** từ ready for work đến work started.
- **Active repair time:** tổng các khoảng thời gian thực sự có người làm việc, nếu hệ thống time tracking đáng tin.
- **Review time:** từ pull request mở đến khi được review/approve.
- **Build/test wait time:** thời gian chờ CI hoặc dependency.
- **Verification time:** từ khi fix sẵn sàng xác minh đến khi acceptance criteria đạt.
- **Total repair cycle time:** từ ready for work đến verified.

Ví dụ:

```text
queue_time = work_started_at - ready_for_work_at
active_time = sum(active_work_intervals)
verification_time = fix_verified_at - fix_ready_for_verification_at
repair_cycle_time = fix_verified_at - ready_for_work_at
```

Active time thường khó đo chính xác vì kỹ sư có thể chuyển ngữ cảnh hoặc xử lý nhiều task. Nếu dữ liệu time tracking không đáng tin, không nên trình bày active time như một số đo chính xác. Cycle time từ event hệ thống thường ổn định và dễ audit hơn.

### 3.2. Khi nào test được xem là đã sửa?

Cần có tiêu chí theo loại nợ:
- Test deterministic: test pass và assertion xác minh đúng behavior.
- Flaky test: nguyên nhân đã được xử lý, test đạt protocol lặp trong điều kiện mục tiêu, first-attempt failure được theo dõi.
- Fixture isolation: test có namespace riêng, cleanup an toàn và chạy song song theo mục tiêu.
- Runtime: thời gian giảm theo baseline đã định mà không loại bỏ coverage quan trọng.
- Test discovery: test được discover và thực thi đúng trong pipeline target.
- Evidence: report, log và metadata được lưu đủ để truy vết.

“Code đã merge” không tự động có nghĩa test đã được sửa. Nếu CI chưa chạy hoặc acceptance criteria chưa đạt, item vẫn ở trạng thái verification pending.

## 4. Thời gian xác nhận lỗi là gì?

Thời gian xác nhận lỗi đo thời gian từ khi nhóm nhận được một báo cáo defect có đủ thông tin tối thiểu đến khi đưa ra quyết định dựa trên bằng chứng: defect được xác nhận, bị bác bỏ hoặc được phân loại lại.

```text
defect_confirmation_time = decision_at - valid_reported_at
```

**Bắt đầu:** thời điểm báo cáo defect có đủ dữ liệu để điều tra ban đầu, ví dụ phiên bản/build bị ảnh hưởng, hành vi mong đợi và thực tế, bước tái hiện hoặc evidence tương đương. Nếu báo cáo ban đầu thiếu thông tin, ghi riêng thời gian chờ bổ sung thông tin; không âm thầm thay đổi timestamp gốc.

**Kết thúc:** thời điểm người có trách nhiệm ghi một quyết định:
- Confirmed: có bằng chứng defect tồn tại trên phiên bản/scope đã nêu.
- Rejected: không tái hiện được và có bằng chứng đủ để bác bỏ theo quy trình.
- Duplicate: liên kết tới defect đã xác nhận khác.
- Not a defect / expected behavior: behavior phù hợp với requirement đã thống nhất.
- Reclassified: vấn đề thuộc test, environment, configuration hoặc data thay vì product defect.

Một ticket chuyển sang “in progress” không có nghĩa defect đã được xác nhận. Cần có quyết định và bằng chứng.

### 4.1. Phân biệt xác nhận defect với xác minh bản sửa

Đây là hai mốc khác nhau:

| Hoạt động | Mục tiêu | Mốc kết thúc |
|---|---|---|
| Defect confirmation | Xác định báo cáo có phản ánh lỗi sản phẩm hay không | Confirmed/rejected/reclassified |
| Fix verification | Xác minh bản sửa giải quyết lỗi và không tạo regression | Fix verified |
| Regression validation | Kiểm tra các hành vi liên quan sau thay đổi | Regression scope passed hoặc có exception rõ |
| Defect closure | Hoàn tất quy trình issue theo chính sách | Closed với evidence và trạng thái release |

Không dùng defect confirmation time để đại diện cho thời gian sửa defect. Một defect có thể được xác nhận trong 30 phút nhưng mất nhiều ngày để sửa và phát hành.

### 4.2. Báo cáo chưa đủ thông tin

Nếu report thiếu version, log hoặc bước tái hiện:
- Ghi `needs_information` và yêu cầu cụ thể.
- Đo thời gian chờ requester bổ sung riêng.
- Giữ timestamp report đầu tiên.
- Ghi timestamp khi đủ thông tin để bắt đầu confirmation clock nếu chính sách dùng valid-report start.
- Theo dõi cả elapsed time từ report đầu tiên đến decision để không che trải nghiệm người báo lỗi.

Nên công bố rõ dashboard dùng `reported_at` hay `valid_reported_at`. Hai cách trả lời hai câu hỏi khác nhau: trải nghiệm đầu-cuối của người báo lỗi và tốc độ xác nhận sau khi có đủ dữ liệu.

## 5. Chuẩn hóa event và timestamp

Ba metric chỉ có thể tính đúng khi hệ thống ghi event nhất quán. Một event record tối thiểu gồm:
- Entity ID: Test Run ID, Failure ID, Test Debt ID hoặc Defect ID.
- Event type: detected, acknowledged, triage completed, ready, work started, fix ready, verified, confirmed/rejected.
- Event timestamp.
- Actor/service tạo event.
- Source system.
- Branch, commit, release và environment nếu liên quan.
- Severity/category và owner tại thời điểm event.
- Correlation ID liên kết CI run, issue tracker và test report.

### 5.1. Event model minh họa

```yaml
failure:
  failure_id: FAIL-8421
  test_run_id: run-2026-12011
  detected_at: "2026-12-11T02:10:00Z"
  acknowledged_at: "2026-12-11T02:18:00Z"
  triage_completed_at: "2026-12-11T02:42:00Z"
  classification: test_defect
  owner: team-checkout
  next_action: isolate_shared_fixture

test_repair:
  debt_id: TD-014
  ready_for_work_at: "2026-12-11T03:00:00Z"
  work_started_at: "2026-12-11T04:00:00Z"
  fix_ready_for_verification_at: "2026-12-12T01:00:00Z"
  fix_verified_at: "2026-12-12T03:30:00Z"

defect:
  defect_id: BUG-4812
  valid_reported_at: "2026-12-11T05:00:00Z"
  decision_at: "2026-12-11T09:15:00Z"
  decision: confirmed
```

Các giá trị chỉ minh họa. Event thực tế nên được append-only hoặc có audit history; không ghi đè timestamp cũ khi ticket được mở lại.

### 5.2. Dùng UTC và xử lý clock skew

Lưu timestamp theo UTC, hiển thị theo timezone người xem. Nếu CI runner, issue tracker và service dùng clock khác nhau, chênh lệch đồng hồ có thể tạo duration âm hoặc sai lệch.

Biện pháp:
- Đồng bộ clock của runner và service bằng cơ chế thời gian chuẩn của hạ tầng.
- Lưu source timestamp và ingestion timestamp nếu event đi qua queue.
- Kiểm tra duration âm hoặc event đến sai thứ tự.
- Ưu tiên timestamp do hệ thống sở hữu lifecycle phát ra.
- Dùng monotonic clock cho duration nội bộ process khi phù hợp; dùng UTC event timestamp để liên kết giữa hệ thống.
- Không tính thời gian bằng cách trừ timestamp hiển thị đã bị làm tròn.

Nếu không xác định được clock đáng tin, đánh dấu measurement invalid thay vì âm thầm thay bằng thời gian hiện tại.

## 6. Quy tắc trạng thái và thời gian chờ

Một workflow có thể có các trạng thái:

```mermaid
flowchart LR
    D[Failure detected] --> A[Acknowledged]
    A --> T[Triage completed]
    T --> C{Classification}
    C -->|Test defect| R[Ready for repair]
    C -->|Product defect| V[Defect confirmation]
    C -->|Environment| E[Infrastructure investigation]
    R --> W[Repair work]
    W --> F[Fix ready]
    F --> Q[Verification]
    Q -->|Pass| X[Resolved]
    Q -->|Fail| W
```

Cần định nghĩa cách tính khi item bị block:
- **Chờ người báo lỗi:** ghi thời gian chờ bổ sung thông tin riêng.
- **Chờ dependency/hạ tầng:** ghi blocked duration và nguyên nhân.
- **Chờ review:** vẫn nằm trong cycle time nếu mục tiêu là lead time.
- **Chờ CI:** vẫn nằm trong repair cycle time nhưng tách thành build/test wait.
- **Tạm dừng có phê duyệt:** chỉ loại khỏi business-hours metric nếu policy đã quy định.
- **Reopen:** giữ lịch sử lần đầu và tạo cycle mới; báo cả initial cycle và latest cycle khi cần.

Không dừng clock chỉ vì ticket được chuyển sang trạng thái “blocked”. Với lead time đầu-cuối, thời gian chờ là một phần trải nghiệm và chi phí. Có thể công bố thêm active time hoặc controllable time, nhưng phải ghi rõ quy tắc loại trừ.

## 7. Chọn đơn vị thời gian và lịch làm việc

Có hai cách phổ biến:
- **Elapsed/calendar time:** thời gian thực trôi qua, bao gồm đêm, cuối tuần và ngày nghỉ.
- **Business time:** thời gian trong lịch làm việc đã định, theo timezone và ngày nghỉ của nhóm.

Elapsed time phù hợp với CI liên tục, release readiness và hệ thống cần phản hồi bất kể giờ. Business time phù hợp với quy trình có đội trực hoặc SLA trong giờ làm việc.

Ví dụ, failure xuất hiện vào tối thứ Sáu và được triage sáng thứ Hai:
- Elapsed time tính cả cuối tuần.
- Business time có thể chỉ tính thời gian làm việc từ lúc bắt đầu ca trực kế tiếp, tùy lịch đã công bố.

Không so sánh metric calendar time của team này với business time của team khác. Lưu loại calendar, timezone, lịch ngày nghỉ và chính sách pause cùng dashboard.

## 8. Tính metric đúng cách

### 8.1. Tính từng duration

Ví dụ:
- Failure detected: 09:00.
- Triage completed: 10:30.
- Test repair ready: 11:00 ngày thứ Hai.
- Fix verified: 15:00 ngày thứ Ba.
- Defect report hợp lệ: 08:00.
- Defect confirmed: 12:00.

Kết quả:
- Time to triage = 1 giờ 30 phút.
- Test repair cycle time = 28 giờ elapsed nếu hai mốc cách nhau đúng 28 giờ.
- Defect confirmation time = 4 giờ.

Các số chỉ minh họa cách tính. Khi báo cáo thực tế, dùng timestamp đầy đủ và quy tắc calendar/business time đã thống nhất.

### 8.2. Median và percentile

Không chỉ dùng average. Một số ticket kéo dài bất thường có thể làm trung bình tăng mạnh và che khuất phần lớn công việc.

Nên báo:
- **Median/P50:** một nửa item hoàn tất nhanh hơn hoặc bằng mức này.
- **P75:** phản ánh nhóm có thời gian xử lý dài hơn mức điển hình.
- **P90/P95:** giúp nhìn tail và các trường hợp chậm.
- **Mean:** hữu ích khi ước lượng tổng chi phí, nhưng nhạy với outlier.
- **Count/sample size:** số item được dùng trong phép tính.

Ví dụ, nếu P50 triage là 25 phút nhưng P90 là 6 giờ, phần lớn failure được phân loại nhanh nhưng một nhóm nhỏ bị chờ lâu. Cần xem theo severity, giờ phát hiện, owner và dependency để tìm nguyên nhân.

### 8.3. Phân biệt completed cohort và open-item aging

Nếu chỉ tính item đã đóng, các item chậm nhất có thể bị loại khỏi mẫu và metric trông tốt giả tạo. Vì vậy, công bố cả:
- Cycle time của cohort đã hoàn tất.
- Aging của item còn mở.
- Số item đang chờ ở từng trạng thái.
- Tỷ lệ item quá SLA/SLO.
- Số item bị reopen.

Không gán duration cuối cho item chưa hoàn tất. Đối với open item, báo age đến thời điểm snapshot và trạng thái hiện tại.

## 9. Phân nhóm để tìm điểm nghẽn

Một con số tổng của cả tổ chức thường không đủ để hành động. Phân nhóm theo:
- Severity/priority.
- Loại failure: product, test, environment, flaky, unknown.
- Test layer: unit, component, integration, UI, end-to-end.
- Component/module/service.
- Team owner và support rotation.
- Branch/release line.
- CI runner, OS, JDK/browser.
- Giờ/ngày phát hiện.
- Có retry/quarantine hay không.
- Mới hay reopened.
- Dependency có liên quan.

Không so sánh team có workload khác nhau mà không xem mix severity và loại công việc. Một team xử lý nhiều defect nghiêm trọng có thể có median cao hơn dù hiệu quả vận hành tốt.

### 9.1. Ví dụ phân tích theo loại failure

| Nhóm | Median triage | P90 triage | Diễn giải cần kiểm tra |
|---|---:|---:|---|
| Unit test failure | 12 phút | 40 phút | Có thể phân loại nhanh nhờ log rõ |
| UI flaky failure | 55 phút | 5 giờ | Có thể thiếu browser trace hoặc owner |
| Environment failure | 35 phút | 8 giờ | Có thể phụ thuộc platform team |
| Product defect report | 1 giờ | 1 ngày | Có thể thiếu bước tái hiện hoặc version |

Số liệu giả định để minh họa. Không dùng bảng ví dụ làm benchmark mặc định; mỗi tổ chức cần xây baseline từ dữ liệu của mình.

## 10. Đặt SLI/SLO và ngưỡng vận hành

SLI là chỉ số đo chất lượng dịch vụ/quy trình; SLO là mục tiêu nội bộ cho chỉ số đó. Không có một ngưỡng triage hoặc sửa test đúng cho mọi tổ chức. Ngưỡng nên phản ánh severity, lịch trực, mức độ criticality và năng lực đội ngũ.

Ví dụ SLO minh họa:
- 90% failure của critical suite được triage trong 60 phút elapsed.
- 90% test defect P1 có fix được xác minh trong 2 ngày làm việc.
- 90% defect report đủ thông tin được xác nhận hoặc phân loại trong 1 ngày làm việc.

Các ngưỡng trên không phải chuẩn chung. Hãy bắt đầu bằng baseline, thống nhất cách đo, sau đó đặt mục tiêu cải thiện có thể đạt được. Có thể đặt SLO khác nhau theo severity và loại failure.

### 10.1. SLO theo mức độ ưu tiên

| Mức | Triage | Test repair | Defect confirmation |
|---|---|---|---|
| Critical/P0 | Phản hồi theo on-call policy | Ưu tiên xử lý liên tục đến khi có mitigation/fix | Xác nhận nhanh để quyết định containment |
| High/P1 | Trong cửa sổ phản hồi ngắn đã công bố | Ưu tiên trong sprint hoặc hotfix | Ưu tiên tái hiện và xác định affected version |
| Medium/P2 | Theo lịch triage định kỳ | Lên kế hoạch theo risk/effort | Xác nhận theo SLA nhóm |
| Low/P3 | Theo backlog review | Gộp vào maintenance | Có thể xử lý theo batch |

Bảng là khung tổ chức, không quy định số giờ cố định. Với P0, dùng quy trình incident/on-call phù hợp thay vì đợi SLA thông thường.

### 10.2. Theo dõi SLO attainment và breach

Công thức đơn giản:

```text
SLO_attainment =
    completed_items_within_target
    / eligible_completed_items
    * 100
```

Báo thêm số item open đã vượt mục tiêu và sample size. Nếu chỉ tính completed item, cần xem open-item aging để tránh bỏ sót các trường hợp chưa xong.

## 11. Dashboard vận hành ba chỉ số

Dashboard nên có ba phần riêng và một góc nhìn tổng hợp.

**Triage**
- Median/P90 time to triage.
- Time to acknowledge.
- Failure chưa được triage và age.
- Tỷ lệ triage trong SLO.
- Phân loại và owner chưa xác định.

**Test repair**
- Median/P90 repair cycle time.
- Queue time, review time, verification time.
- Test debt đang mở và tuổi backlog.
- First-attempt failure rate trước/sau fix.
- Reopen và fix verification failure.
- Số test quarantined và quarantine age.

**Defect confirmation**
- Median/P90 confirmation time.
- Báo cáo đang chờ thông tin.
- Tỷ lệ confirmed/rejected/duplicate/reclassified.
- Defect theo severity và component.
- Thời gian từ report đầu tiên đến decision.
- Defect reopened sau khi xác nhận.

Góc nhìn tổng hợp có thể hiển thị volume, trend theo tuần/release và SLO attainment. Tránh xếp hạng team chỉ dựa trên median nếu workload, severity và độ phức tạp khác nhau.

## 12. Dữ liệu nguồn và cách nối các hệ thống

Các timestamp thường nằm ở nhiều hệ thống:
- CI provider: run created, job started, test failed, retry, artifact uploaded.
- Test report: test ID, start/end, failure signature.
- Issue tracker: created, accepted, triaged, assigned, ready, in progress, resolved, reopened.
- Git provider: pull request opened, review, approved, merged.
- Test management: defect confirmation, test execution và evidence.
- Observability: service incident, dependency degradation, trace và log.
- Release system: patch candidate, validation, approval và deployment.

Dùng correlation ID hoặc foreign key để liên kết. Không ghép ticket với run chỉ dựa trên tên test hoặc timestamp gần nhau nếu có nhiều execution đồng thời.

### 12.1. Data contract tối thiểu

| Field | Ý nghĩa |
|---|---|
| failure_id | Định danh failure cụ thể |
| test_run_id | CI run tạo ra failure |
| test_id | Test ổn định |
| detected_at | Timestamp failure đầu tiên |
| triage_completed_at | Triage hoàn tất |
| classification | Product/test/environment/unknown |
| debt_id | Work item sửa test nếu có |
| ready_for_work_at | Bắt đầu repair cycle |
| fix_verified_at | Fix test được xác minh |
| defect_id | Defect sản phẩm được báo cáo |
| valid_reported_at | Báo cáo đủ thông tin |
| decision_at | Defect được xác nhận/bác bỏ |
| owner/team | Người hoặc nhóm chịu trách nhiệm |
| severity | Mức độ ảnh hưởng |
| reopen_count | Số lần mở lại |

Một failure có thể tạo nhiều work item: test repair và product defect. Không ép chúng vào cùng một ID hoặc cùng một duration.

## 13. Truy vấn dữ liệu minh họa

Nếu dữ liệu event được lưu trong bảng có timestamp đã chuẩn hóa, có thể tính duration bằng SQL. Ví dụ PostgreSQL:

```sql
SELECT
    failure_id,
    EXTRACT(EPOCH FROM
        (triage_completed_at - detected_at)
    ) / 60.0 AS triage_minutes
FROM failure_metrics
WHERE detected_at IS NOT NULL
  AND triage_completed_at IS NOT NULL;
```

Tính repair cycle time:

```sql
SELECT
    debt_id,
    EXTRACT(EPOCH FROM
        (fix_verified_at - ready_for_work_at)
    ) / 3600.0 AS repair_hours
FROM test_debt_metrics
WHERE ready_for_work_at IS NOT NULL
  AND fix_verified_at IS NOT NULL;
```

Tính defect confirmation time:

```sql
SELECT
    defect_id,
    EXTRACT(EPOCH FROM
        (decision_at - valid_reported_at)
    ) / 3600.0 AS confirmation_hours
FROM defect_metrics
WHERE valid_reported_at IS NOT NULL
  AND decision_at IS NOT NULL;
```

Các truy vấn là ví dụ về phép tính, không phải schema chuẩn. Trước khi dùng, cần kiểm tra null, timestamp sai thứ tự, timezone, duplicate event, reopen và policy về pause. Không lấy duration âm hoặc record thiếu mốc làm số liệu hợp lệ.

### 13.1. Tính percentile

PostgreSQL hỗ trợ ordered-set aggregate:

```sql
SELECT
    percentile_cont(0.50) WITHIN GROUP
        (ORDER BY triage_minutes) AS p50,
    percentile_cont(0.90) WITHIN GROUP
        (ORDER BY triage_minutes) AS p90,
    COUNT(*) AS sample_count
FROM (
    SELECT EXTRACT(EPOCH FROM
        (triage_completed_at - detected_at)
    ) / 60.0 AS triage_minutes
    FROM failure_metrics
    WHERE detected_at IS NOT NULL
      AND triage_completed_at IS NOT NULL
) AS durations;
```

Tính percentile trên completed cohort và công bố sample count. Nếu cần so sánh theo severity hoặc loại failure, thêm group dimension nhưng tránh tạo quá nhiều nhóm có mẫu quá nhỏ.

## 14. Ví dụ tổng hợp một failure từ CI đến xác nhận defect

Một integration test thất bại trên release candidate:
- 09:10 CI ghi nhận first-attempt failure.
- 09:18 người trực xác nhận đã nhận cảnh báo.
- 09:42 triage kết luận có khả năng là product defect, gán owner.
- 10:05 report defect có đủ version, request ID và bước tái hiện.
- 12:20 nhóm xác nhận lỗi tồn tại trên release candidate.
- 13:00 một test assertion phụ được xác định là cần sửa.
- Ngày hôm sau 11:00 test fix được merge và chạy repeated verification thành công.

Tính:
- Time to acknowledge = 8 phút.
- Time to triage = 32 phút.
- Defect confirmation time = 2 giờ 15 phút (từ 10:05 đến 12:20).
- Test repair cycle time phụ thuộc mốc `ready_for_work_at` được ghi cho test assertion; không tự lấy 13:00 nếu item chưa được triage/ready.
- Defect fix time là một metric khác và cần mốc riêng nếu muốn theo dõi.

Ví dụ này cho thấy không thể dùng thời điểm CI xanh để thay cho tất cả ba chỉ số. Mỗi quy trình có entity, owner và event riêng.

## 15. Cách diễn giải số liệu để cải thiện quy trình

Khi metric xấu đi, hãy tìm điểm nghẽn theo từng khoảng:
- Triage dài: thiếu log, thiếu owner rotation, report không đủ context, queue alert quá nhiều hoặc phân loại không rõ.
- Repair cycle dài: backlog ưu tiên thấp, phụ thuộc team khác, review chậm, CI feedback lâu hoặc acceptance criteria mơ hồ.
- Confirmation dài: thiếu reproduction, không biết affected version, môi trường không ổn định hoặc tranh luận requirement.
- P50 tốt nhưng P90 xấu: một nhóm case có điều kiện đặc biệt hoặc không có owner.
- Metric giảm nhưng reopen tăng: có thể đóng item quá sớm hoặc xác minh chưa đủ.
- Triage nhanh nhưng repair tăng: nhóm phân loại nhanh nhưng thiếu năng lực hoặc capacity để sửa.
- Confirmation nhanh nhưng rejected tăng: có thể tiêu chí xác nhận quá vội hoặc report intake kém.

Metric là tín hiệu để đặt câu hỏi, không tự giải thích nguyên nhân. Kết hợp phỏng vấn người thực hiện, ticket history, logs và sample review trước khi thay đổi quy trình.

## 16. Tránh metric bị thao túng hoặc gây hành vi sai

Một metric đơn lẻ có thể khuyến khích hành vi không mong muốn:
- Đóng triage sớm bằng cách gán owner nhưng chưa phân loại.
- Đánh dấu report `needs_information` để dừng đồng hồ.
- Đóng test debt ngay sau merge dù chưa verify.
- Chia một defect thành nhiều ticket nhỏ để giảm cycle time.
- Chỉ đo item đã hoàn tất và bỏ qua backlog đang già đi.
- Hạ severity để đạt SLO.
- Retry đến pass rồi ghi nhận là success.
- Không tạo ticket cho failure khó xử lý để metric đẹp hơn.

Biện pháp:
- Định nghĩa event và state transition bắt buộc.
- Audit một mẫu record định kỳ.
- Báo completed duration cùng open aging.
- Theo dõi reopen, retry, false positive và defect escape.
- Giữ raw result và first-attempt result.
- Phân nhóm severity và failure type.
- Không dùng metric này làm thước đo năng suất cá nhân đơn lẻ.
- Cho phép hiệu chỉnh dữ liệu sai có audit trail, không sửa âm thầm.

## 17. Quy trình review metric định kỳ

Một buổi review tuần hoặc theo release có thể theo trình tự:

1. Kiểm tra dữ liệu thiếu, timestamp âm và mapping ID lỗi.
2. Xem volume và sample size của từng metric.
3. Xem median, P90/P95 và xu hướng theo thời gian.
4. Kiểm tra open-item aging và SLO breach.
5. Phân nhóm theo severity, component, team và failure type.
6. Chọn một vài case chậm nhất để đọc timeline.
7. Xác định bottleneck có thể kiểm soát.
8. Chọn hành động cải thiện và owner.
9. Đặt kỳ đo lại để kiểm tra tác động.
10. Ghi lại thay đổi định nghĩa nếu metric contract được cập nhật.

Không thay đổi định nghĩa metric giữa kỳ mà không version hóa. Nếu phải đổi mốc bắt đầu/kết thúc, ghi ngày hiệu lực và tính lại baseline khi có thể.

## 18. Mẫu metric contract

Một metric contract giúp mọi dashboard và báo cáo dùng cùng một định nghĩa:

```yaml
metrics:
  - name: time_to_triage
    entity: failure
    start_event: failure_detected
    end_event: triage_completed
    unit: minutes
    calendar: elapsed
    include_reopened: first_triage_cycle
    segment_by:
      - severity
      - failure_class
      - component
    report:
      - p50
      - p90
      - sample_count
      - open_aging

  - name: test_repair_cycle_time
    entity: test_debt
    start_event: ready_for_work
    end_event: fix_verified
    unit: hours
    calendar: elapsed
    report:
      - p50
      - p90
      - queue_time
      - verification_time

  - name: defect_confirmation_time
    entity: defect
    start_event: valid_reported
    end_event: confirmed_or_rejected
    unit: hours
    calendar: business
    report:
      - p50
      - p90
      - decision_breakdown
      - open_aging
```

Đây là ví dụ contract. Tổ chức cần bổ sung timezone, business calendar, pause policy, reopen policy, owner và data source. Không đổi tên metric nhưng thay ngữ nghĩa mà không cập nhật version.

## 19. Checklist triển khai ba chỉ số

**Định nghĩa**
- [ ] Time to triage có start/end event rõ.
- [ ] Time to acknowledge được tách nếu cần.
- [ ] Test repair bắt đầu từ trạng thái ready và kết thúc sau verification.
- [ ] Defect confirmation tách khỏi fix verification.
- [ ] Elapsed time/business time và pause policy được công bố.
- [ ] Reopen và duplicate được xử lý nhất quán.

**Dữ liệu**
- [ ] Có ID liên kết CI run, test, debt item và defect.
- [ ] Timestamp lưu UTC và có source event.
- [ ] Clock skew, null và duration âm được kiểm tra.
- [ ] First-attempt result và retry được giữ riêng.
- [ ] Open item được theo dõi bằng aging.
- [ ] Metric có sample count và cohort definition.

**Báo cáo**
- [ ] Có median, P90/P95 và mean khi phù hợp.
- [ ] Có phân nhóm severity, component, failure type và owner.
- [ ] Có SLO attainment và breach.
- [ ] Có reopen, retry, skipped/quarantined và defect escape làm metric bảo vệ.
- [ ] Không dùng một con số tổng để xếp hạng team khác workload.
- [ ] Dashboard liên kết tới ticket và evidence gốc.

**Cải thiện**
- [ ] Review case chậm nhất để tìm bottleneck.
- [ ] Có hành động, owner và kỳ đo lại.
- [ ] Acceptance criteria của test repair có thể kiểm chứng.
- [ ] Định nghĩa metric được version hóa.
- [ ] Kết quả sau thay đổi được so sánh với baseline tương đương.

Thời gian triage, thời gian sửa test và thời gian xác nhận lỗi đo ba phần khác nhau của quy trình kiểm thử. Định nghĩa mốc bắt đầu/kết thúc rõ ràng, lưu event có thể truy vết, tách queue time khỏi active work và phân biệt xác nhận defect với xác minh bản sửa. Theo dõi median cùng P90/P95, sample size và open-item aging; phân nhóm theo severity và loại failure để tìm điểm nghẽn. Dùng metric để cải thiện luồng công việc, không để một con số đơn lẻ thay thế việc đọc evidence và đánh giá chất lượng.
