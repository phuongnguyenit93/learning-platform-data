# Tái hiện trạng thái phân tích bất đồng bộ hoặc kết quả thuộc commit cũ

Trong continuous inspection, scanner thường gửi yêu cầu phân tích lên dịch vụ rồi nhận một analysis ID để theo dõi trạng thái. Phân tích có thể hoàn tất sau vài giây hoặc vài phút, trong khi developer tiếp tục push commit mới và tạo thêm PR run. Vì kết quả được trả về bất đồng bộ qua polling, webhook hoặc callback, thứ tự hoàn tất có thể khác thứ tự commit.

Một lỗi phổ biến xảy ra khi pipeline chỉ lưu “trạng thái mới nhất của PR” mà không kiểm tra commit và analysis tương ứng. Ví dụ, commit C1 được gửi phân tích trước nhưng xử lý lâu. Developer push C2; phân tích C2 hoàn tất và quality gate Passed. Sau đó callback cũ của C1 đến muộn, trả Failed và ghi đè trạng thái PR. PR lúc này hiển thị kết quả thuộc commit cũ như thể đó là kết quả của commit hiện tại.

Bài thực hành này tái hiện lỗi đó, truy nguyên dữ liệu bất đồng bộ, xác định điều kiện để một kết quả được phép cập nhật PR status và kiểm chứng cách sửa. Mục tiêu là bảo đảm mỗi kết quả được gắn với đúng repository, PR, commit, merge revision, analysis run và cấu hình inspection. Lịch sử của analysis cũ vẫn được giữ để audit, nhưng kết quả cũ không được đại diện cho revision mới.

## 1. Mục tiêu thực hành

Sau bài lab, người học có thể:
- Mô tả luồng submit, queue, execute, persist và publish status của một analysis bất đồng bộ.
- Phân biệt commit SHA, PR ID, CI run ID, analysis ID và policy revision.
- Tái hiện callback đến sai thứ tự và kết quả cũ ghi đè trạng thái mới.
- Phân biệt trạng thái analysis với kết quả quality gate.
- Nhận biết report stale, pending, failed, canceled và unavailable.
- Thiết kế điều kiện kiểm tra trước khi cập nhật required status.
- Xử lý callback trùng, callback đến muộn và event không đúng thứ tự.
- Viết test tái hiện race condition một cách xác định.
- Kiểm tra cả source head SHA và merge-result SHA khi pipeline phân tích synthetic merge commit.
- Lưu bằng chứng để giải thích vì sao một PR được đánh dấu Passed hoặc Failed.

Bài sử dụng một nền tảng CI và analyzer giả định. Tên API, field và trạng thái là ví dụ khái niệm; khi áp dụng cần ánh xạ theo sản phẩm đang dùng.

## 2. Kịch bản và dữ liệu đầu vào

Một repository có PR số 42. Developer liên tục push thay đổi lên cùng PR.

| Thuộc tính | Lần chạy đầu | Lần chạy thứ hai |
|---|---|---|
| PR | 42 | 42 |
| Commit head | C1 = a1b2c3 | C2 = d4e5f6 |
| CI run | run-701 | run-702 |
| Analysis ID | analysis-9001 | analysis-9002 |
| Profile revision | java-profile-12 | java-profile-12 |
| Gate revision | pr-gate-4 | pr-gate-4 |
| Trạng thái ban đầu | Queued | Queued |

C1 được gửi trước C2. Tuy nhiên, analysis-9001 mất nhiều thời gian ở queue. Analysis-9002 được xử lý nhanh hơn.

~~~text
Thời gian        Sự kiện
10:00:00         PR #42 đang ở commit C1
10:00:05         run-701 submit analysis-9001 cho C1
10:00:06         analysis-9001 = QUEUED
10:02:00         Developer push commit C2
10:02:05         run-702 submit analysis-9002 cho C2
10:02:06         analysis-9002 = QUEUED
10:03:10         analysis-9002 hoàn tất, Quality Gate = PASSED
10:03:12         PR status được cập nhật PASSED cho C2
10:05:30         analysis-9001 hoàn tất, Quality Gate = FAILED
10:05:32         callback cũ cập nhật PR status FAILED
~~~

Kết quả cuối cùng sai: PR đang ở C2 nhưng status hiển thị kết quả của C1.

## 3. Các định danh không được dùng thay thế cho nhau

Trước khi tái hiện, hãy hiểu vai trò của từng ID.

| Định danh | Đại diện cho | Dùng để |
|---|---|---|
| Repository/project key | Dự án được phân tích | Xác định phạm vi tài nguyên |
| PR ID | Yêu cầu thay đổi | Nhóm các commit trong cùng PR |
| Head commit SHA | Commit mới nhất từ source branch | Xác định nội dung developer đang review |
| Target tip SHA | Commit mới nhất của nhánh đích | Xác định nền để merge |
| Merge-result SHA | Commit tổng hợp dùng để kiểm tra tích hợp | Xác định chính xác candidate đã phân tích |
| CI run ID | Một lần thực thi workflow | Truy nguyên job và log |
| Analysis ID | Một lần phân tích cụ thể trên dịch vụ | Poll/callback và lấy report |
| Generation/attempt | Thứ tự lần chạy mong muốn trong PR | Phân biệt lần chạy mới và cũ |
| Profile/gate/scope revision | Chính sách được dùng | Giải thích finding và gate |
| Status check SHA | Commit mà status được gắn vào | Ngăn kết quả gắn nhầm commit |

Không dùng PR ID một mình làm khóa cập nhật trạng thái. Cùng một PR có thể có nhiều commit, nhiều run và nhiều analysis đang pending đồng thời.

Cũng không dùng timestamp hoàn tất làm tiêu chí duy nhất để xác định kết quả mới nhất. Một analysis cũ có thể hoàn tất sau analysis mới; thời điểm callback đến không chứng minh kết quả đó thuộc revision hiện hành.

## 4. Phân biệt trạng thái analysis và quality gate

Analysis lifecycle và quality gate result là hai lớp trạng thái khác nhau.

### 4.1. Analysis lifecycle

Một vòng đời minh họa:

~~~text
SUBMITTED -> QUEUED -> RUNNING -> COMPLETED
                         |           |
                         |           +-> report + gate result
                         |
                         +-> FAILED / CANCELED / EXPIRED
~~~

Tên trạng thái phụ thuộc analyzer. Một số nền tảng có thể dùng PENDING, IN_PROGRESS, SUCCESS hoặc ERROR.

### 4.2. Quality gate result

Chỉ khi analysis hoàn tất và report hợp lệ mới có thể đánh giá gate:

- PASSED: analysis hoàn tất, policy đạt.
- FAILED: analysis hoàn tất, policy không đạt.
- ERROR: không thể xác định kết quả do lỗi analyzer/hạ tầng.
- PENDING: chưa có kết quả cuối.
- STALE: kết quả không còn khớp revision cần kiểm tra.
- CANCELED: analysis đã bị hủy.
- MISSING: chưa có report bắt buộc.

Không chuyển ERROR, PENDING hoặc MISSING thành PASSED. Không trình bày lỗi hạ tầng như Quality Gate Failed vì hai trạng thái yêu cầu cách xử lý khác nhau.

## 5. Chuẩn bị môi trường tái hiện

Có thể dùng một mock analyzer hoặc test harness để tạo kết quả theo lịch có kiểm soát. Không cần kết nối analyzer production.

Chuẩn bị các đối tượng giả định:

~~~json
{
  "repository": "payments-service",
  "pullRequest": 42,
  "currentHeadSha": "d4e5f6",
  "currentMergeSha": "m-222",
  "latestGeneration": 2,
  "analyses": [
    {
      "analysisId": "analysis-9001",
      "runId": "run-701",
      "headSha": "a1b2c3",
      "mergeSha": "m-111",
      "generation": 1,
      "state": "QUEUED"
    },
    {
      "analysisId": "analysis-9002",
      "runId": "run-702",
      "headSha": "d4e5f6",
      "mergeSha": "m-222",
      "generation": 2,
      "state": "QUEUED"
    }
  ]
}
~~~

Đây là fixture minh họa. Mỗi analysis cần giữ riêng metadata của nó. Không ghi đè record analysis-9001 bằng thông tin của analysis-9002.

### 5.1. Điều kiện môi trường

- Có thể tạo hai lần chạy độc lập cho cùng PR.
- Có thể trì hoãn callback của lần chạy đầu.
- Có thể trả kết quả theo thứ tự do người thực hành chỉ định.
- Có thể quan sát trạng thái PR và trạng thái của từng analysis.
- Có log hoặc event record cho submit, queue, completion và status update.
- Có cách reset dữ liệu test để chạy lại cùng kịch bản.

Nếu dùng hệ thống thật, hãy chạy trong repository thử nghiệm và không thay đổi required checks của nhánh production trong lúc tái hiện.

## 6. Tái hiện lỗi bằng callback đến sai thứ tự

Thực hiện theo trình tự:

1. Tạo PR #42 ở commit C1.
2. Khởi chạy run-701 và submit analysis-9001.
3. Giữ analysis-9001 ở trạng thái QUEUED.
4. Push C2 lên cùng PR.
5. Khởi chạy run-702 và submit analysis-9002.
6. Cho analysis-9002 hoàn tất với gate PASSED.
7. Xác nhận PR status đang PASSED và gắn với C2.
8. Sau đó mới cho analysis-9001 hoàn tất với gate FAILED.
9. Quan sát PR status sau callback cũ.

### 6.1. Kết quả mong đợi khi tái hiện bug

Với implementation lỗi, event handler có thể chỉ tìm PR ID rồi cập nhật status:

~~~text
onAnalysisCompleted(event):
    pr = findPullRequest(event.pullRequestId)
    pr.status = event.qualityGate
    save(pr)
~~~

Handler này không xác minh commit SHA hoặc generation. Callback C1 đến sau nên ghi đè trạng thái C2.

### 6.2. Quan sát cần ghi

| Quan sát | Giá trị |
|---|---|
| PR head hiện tại | C2 |
| Analysis hoàn tất sau cùng | analysis-9001 |
| Commit của analysis hoàn tất sau cùng | C1 |
| Commit của PR | C2 |
| PR status sau callback | FAILED |
| Status check SHA | Có thể bị gắn sai hoặc không rõ |
| Kết luận | Bug stale-result overwrite được tái hiện |

Lỗi không nằm ở việc analysis-9001 trả FAILED. Kết quả đó có thể hoàn toàn đúng cho C1. Lỗi nằm ở việc hệ thống dùng kết quả C1 để đại diện cho C2.

## 7. Tái hiện bằng test bất đồng bộ có thể điều khiển

Một cách ổn định là dùng promise/deferred task để quyết định analysis nào hoàn tất trước. Ví dụ dưới đây là pseudocode JavaScript, minh họa ý tưởng chứ không phụ thuộc framework cụ thể.

~~~javascript
function deferred() {
  let resolve;
  let reject;

  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}

const first = deferred();
const second = deferred();

const runC1 = submitAnalysis({
  pr: 42,
  headSha: "a1b2c3",
  analysisId: "analysis-9001"
}, first.promise);

const runC2 = submitAnalysis({
  pr: 42,
  headSha: "d4e5f6",
  analysisId: "analysis-9002"
}, second.promise);

// C2 hoàn tất trước.
second.resolve({ state: "COMPLETED", gate: "PASSED" });
await runC2;

// C1 hoàn tất sau.
first.resolve({ state: "COMPLETED", gate: "FAILED" });
await runC1;
~~~

Test cần kiểm tra trạng thái cuối của PR. Với handler lỗi, trạng thái có thể thành FAILED dù current head vẫn là C2.

### 7.1. Vì sao test này tốt?

- Không phụ thuộc timing ngẫu nhiên của mạng.
- Không cần sleep dài.
- Thứ tự event được điều khiển rõ.
- Có thể chạy lặp lại.
- Có thể kiểm tra chính xác trạng thái trước và sau từng callback.

Trong test thực tế, hãy inject clock, queue adapter hoặc event dispatcher để kiểm soát thứ tự thay vì phụ thuộc thời gian thực.

## 8. Tìm nguyên nhân gốc trong dữ liệu và event handler

Khi bug đã được tái hiện, kiểm tra nơi hệ thống lưu và cập nhật trạng thái.

### 8.1. Kiểm tra record analysis

Mỗi analysis nên giữ:
- analysis_id.
- repository_id.
- pull_request_id.
- head_sha.
- target_sha.
- merge_sha nếu có.
- ci_run_id.
- generation hoặc attempt.
- profile_revision.
- gate_revision.
- scope_revision.
- lifecycle_state.
- gate_result.
- created_at/submitted_at/completed_at.

Nếu record chỉ lưu PR ID và gate result, hệ thống không đủ thông tin để ngăn kết quả cũ ghi đè.

### 8.2. Kiểm tra event payload

Một callback completion nên mang đủ định danh để xác định analysis gốc:

~~~json
{
  "eventId": "evt-5002",
  "eventType": "analysis.completed",
  "analysisId": "analysis-9002",
  "repository": "payments-service",
  "pullRequest": 42,
  "ciRunId": "run-702",
  "headSha": "d4e5f6",
  "targetSha": "t-222",
  "mergeSha": "m-222",
  "generation": 2,
  "analysisState": "COMPLETED",
  "qualityGate": "PASSED"
}
~~~

Payload thực tế có thể khác. Điều quan trọng là callback phải truy được analysis record bất biến thay vì chỉ mang PR ID.

### 8.3. Kiểm tra đường cập nhật status

Tìm:
- Handler nhận webhook/callback.
- Polling worker ghi kết quả.
- API cập nhật commit status.
- PR status aggregator.
- Database update/upsert.
- Logic xác định “latest analysis”.
- Retry handler và duplicate event handling.

Nếu nhiều thành phần cùng cập nhật PR status, cần một quy tắc nhất quán để tránh race giữa callback, polling và CI job.

## 9. Định nghĩa điều kiện để kết quả được áp dụng

Một kết quả chỉ được phép cập nhật required status khi nó khớp với lần kiểm tra hiện hành.

Điều kiện thường gồm:
- Repository/project đúng.
- PR đúng.
- Analysis ID tồn tại và thuộc run được mong đợi.
- Head SHA khớp source head hiện tại.
- Target SHA hoặc merge SHA khớp candidate hiện tại nếu pipeline kiểm tra merge result.
- Generation/attempt khớp lần chạy hiện hành.
- Profile/gate/scope revision thuộc policy được chấp nhận.
- Analysis đã ở trạng thái terminal hợp lệ.
- Event không cũ hơn state đã được ghi nhận cho cùng analysis.

Không phải hệ thống nào cũng cần mọi field, nhưng ít nhất phải xác định chính xác revision được kiểm tra và lần chạy đang có quyền cập nhật status.

### 9.1. Quy tắc cho PR chỉ phân tích source head

Nếu analyzer phân tích source head:
- So sánh event.headSha với PR.currentHeadSha.
- Chỉ kết quả khớp head hiện tại mới cập nhật PR status.
- Status check phải gắn với chính SHA đó.

### 9.2. Quy tắc cho PR phân tích synthetic merge commit

Nếu CI tạo merge result để kiểm tra tích hợp:
- Lưu source head SHA.
- Lưu target tip SHA.
- Lưu synthetic merge SHA.
- Chỉ chấp nhận kết quả cho đúng bộ revision đã build.

Khi target branch tiến, merge SHA có thể đổi dù source head không đổi. Kết quả merge cũ lúc đó không đại diện cho candidate mới.

### 9.3. Policy revision cũng có thể làm kết quả cũ

Cùng commit có thể được phân tích lại sau khi rule/profile/gate thay đổi. Nếu required policy hiện tại là revision mới, report theo profile cũ có thể không còn hợp lệ để quyết định merge.

Do đó, expected analysis context có thể gồm commit tuple và policy revision. Cần định nghĩa rõ liệu thay đổi policy có yêu cầu chạy lại analysis hay không.

## 10. Sửa handler để bỏ qua kết quả stale

Một handler an toàn cần phân biệt lưu lịch sử analysis với cập nhật trạng thái hiện hành.

Pseudocode:

~~~text
handleAnalysisCompleted(event):
    analysis = findAnalysis(event.analysisId)

    if analysis does not exist:
        recordUnknownEvent(event)
        return

    if event.repository != analysis.repository:
        rejectAndAudit(event, "repository_mismatch")
        return

    if event.headSha != analysis.headSha:
        rejectAndAudit(event, "head_sha_mismatch")
        return

    if event.generation != analysis.generation:
        rejectAndAudit(event, "generation_mismatch")
        return

    persistTerminalResult(analysis, event)

    current = getCurrentPullRequestContext(analysis.pullRequestId)

    if event.headSha != current.headSha:
        markAnalysisAsHistorical(analysis, "stale_head")
        return

    if current.mergeSha exists and event.mergeSha != current.mergeSha:
        markAnalysisAsHistorical(analysis, "stale_merge")
        return

    if event.generation != current.latestGeneration:
        markAnalysisAsHistorical(analysis, "superseded")
        return

    if not policyRevisionIsCurrent(event, current):
        markAnalysisAsHistorical(analysis, "stale_policy")
        return

    updateRequiredStatus(
        commitSha = event.checkedSha,
        result = event.qualityGate
    )
~~~

Tên hàm và field chỉ để diễn tả quy tắc. Trong implementation thật, cần xác minh tính nguyên tử giữa việc đọc current context và ghi status.

### 10.1. Không xóa kết quả cũ

Analysis C1 vẫn có giá trị lịch sử:
- Giúp điều tra finding tại thời điểm C1.
- Hỗ trợ audit.
- Giải thích vì sao run-701 fail.
- Cho phép so sánh với C2.

Chỉ không được dùng nó làm trạng thái hiện hành của PR khi PR đã chuyển sang C2.

### 10.2. Trạng thái STALE/SUPERSEDED

Nên lưu lý do kết quả không còn được dùng:
- stale_head.
- stale_merge.
- superseded_by_newer_generation.
- stale_policy.
- canceled_after_new_commit.

Những trạng thái này giúp dashboard và log giải thích vì sao callback đã được nhận nhưng không cập nhật required check.

## 11. Ngăn event cũ trong cùng một analysis ghi đè trạng thái mới

Ngoài race giữa hai commit, một analysis duy nhất cũng có thể phát event sai thứ tự.

Ví dụ:
1. Event RUNNING được phát.
2. Analysis hoàn tất và event COMPLETED được xử lý.
3. Một event RUNNING cũ bị retry và đến muộn.
4. Handler ghi state trở lại RUNNING.

Cần đảm bảo state transition đơn điệu hoặc có version/sequence number.

### 11.1. Event sequence

Nếu nền tảng cung cấp event sequence hoặc version:
- Lưu sequence lớn nhất đã xử lý.
- Bỏ qua event có sequence nhỏ hơn hoặc bằng.
- Xác minh event ID để chống duplicate.
- Chỉ cho phép transition hợp lệ.

### 11.2. State transition guard

Một state machine có thể quy định:
- QUEUED → RUNNING.
- RUNNING → COMPLETED.
- RUNNING → FAILED.
- QUEUED/RUNNING → CANCELED theo policy.
- COMPLETED không quay về RUNNING.
- FAILED không tự chuyển về RUNNING; lần thử mới tạo analysis/generation khác.

Không nên dùng timestamp client gửi làm thứ tự tuyệt đối vì đồng hồ giữa các hệ thống có thể lệch.

## 12. Xử lý callback trùng và retry

Webhook/callback thường có cơ chế retry khi consumer không xác nhận. Một event có thể đến nhiều lần.

### 12.1. Idempotent event handling

Lưu event ID hoặc một khóa duy nhất để phát hiện event đã xử lý. Khi nhận event trùng:
- Không tạo analysis record mới.
- Không áp dụng side effect lần nữa.
- Có thể trả response success để ngăn retry tiếp nếu event đã được xử lý hợp lệ.
- Giữ audit event nếu cần.

### 12.2. Không suy luận “mới nhất” từ thời gian nhận

Callback retry của analysis cũ có thể đến sau kết quả mới. Thứ tự nhận event không phải thứ tự commit hoặc thứ tự submit.

Ưu tiên:
- Generation do hệ thống tạo.
- Commit/merge SHA.
- Analysis ID.
- Event sequence/version.
- Policy revision.

Timestamp vẫn hữu ích cho timeline và điều tra, nhưng không nên là khóa duy nhất để chấp nhận kết quả.

### 12.3. Polling và webhook cùng tồn tại

Nếu CI poll trạng thái trong khi webhook cũng cập nhật, cả hai đường có thể ghi đồng thời. Cần:
- Cùng dùng một hàm xác thực result context.
- Cùng dùng state transition guard.
- Có transaction hoặc compare-and-set khi ghi.
- Dedupe event và result.
- Không để polling path có quyền bỏ qua stale check.

## 13. Cập nhật trạng thái một cách nguyên tử

Một lỗi khác xuất hiện khi hệ thống đọc current SHA, sau đó có commit mới đến, rồi callback cũ vẫn ghi status dựa trên giá trị vừa đọc.

Ví dụ:
1. Handler đọc PR head = C1.
2. Developer push C2.
3. Handler ghi kết quả C1 lên PR status mà không kiểm tra lại.
4. C2 đã là head nhưng status cũ vừa được publish.

Đây là race giữa check và update.

### 13.1. Compare-and-set

Có thể dùng optimistic concurrency:
- Đọc PR generation/version.
- Tính điều kiện chấp nhận.
- Ghi status chỉ nếu generation vẫn không đổi.
- Nếu version đã thay đổi, bỏ cập nhật và đánh dấu stale.

Pseudocode:

~~~sql
UPDATE pull_request_status
SET result = :result,
    checked_sha = :checked_sha,
    analysis_id = :analysis_id
WHERE pull_request_id = :pr_id
  AND current_head_sha = :checked_sha
  AND generation = :generation;
~~~

Nếu số row cập nhật bằng 0, context đã đổi hoặc không khớp; không retry cùng write mù quáng. Đọc lại context và đánh dấu result là stale/superseded.

SQL chỉ minh họa điều kiện. Cần dùng transaction, isolation và schema phù hợp hệ thống thật.

### 13.2. Outbox hoặc event ordering

Với kiến trúc event-driven, có thể dùng transactional outbox hoặc partition key theo PR để bảo đảm event liên quan được xử lý theo thứ tự mong muốn. Dù vậy, vẫn nên giữ SHA/generation guard vì event có thể được replay hoặc gửi từ nguồn khác.

## 14. Status check phải gắn với commit được kiểm tra

Status check không nên chỉ gắn với PR number. Nhiều Git provider gắn check/status với commit SHA.

Cần xác minh:
- Check được publish cho SHA nào.
- PR hiện đang trỏ đến SHA nào.
- Check của C1 còn hiển thị lịch sử hay bị nhầm thành required check của C2.
- Check name có ổn định không.
- App/integration nào tạo status.
- Có nhiều workflow dùng cùng check name không.

### 14.1. Không tái sử dụng status của commit cũ

Khi C2 được push:
- Required check cho C2 cần pending cho đến khi C2 được phân tích.
- Result của C1 vẫn nằm trên C1.
- Không copy pass/fail của C1 sang C2.
- Không coi analysis C1 là bằng chứng cho C2.

### 14.2. Check name và producer identity

Nếu nhiều workflow cùng publish một check name, có thể gây nhầm lẫn hoặc kết quả không nhất quán. Nên xác định producer rõ ràng và dùng check context ổn định theo loại kiểm tra.

## 15. Xử lý khi commit mới đến trong lúc analysis cũ đang chạy

Có thể chọn một trong các chiến lược:

### 15.1. Cho chạy song song

Ưu điểm:
- Không phải chờ analysis cũ.
- Dễ giữ lịch sử đầy đủ.

Nhược điểm:
- Tăng tải analyzer.
- Nhiều callback có thể đến sai thứ tự.
- Cần generation/SHA guard.

### 15.2. Hủy analysis cũ

Khi có commit mới, yêu cầu cancel analysis cũ nếu API hỗ trợ.

Ưu điểm:
- Giảm compute.
- Giảm queue load.

Nhược điểm:
- Hủy có thể không tức thời.
- Callback hoàn tất có thể đã được gửi.
- Cancel request không bảo đảm worker dừng ngay.

Ngay cả khi cancel, vẫn phải xử lý stale callback an toàn.

### 15.3. Coalesce hoặc debounce

Nếu developer push nhiều commit liên tiếp, hệ thống có thể chờ một khoảng ngắn rồi chỉ submit analysis cho head mới nhất.

Ưu điểm:
- Giảm số analysis dư thừa.

Nhược điểm:
- Tăng thời gian chờ trước khi bắt đầu scan.
- Cần bảo đảm PR không bị bỏ kiểm tra.
- Full analysis vẫn phải chạy trước merge theo policy.

Dù chọn chiến lược nào, required status phải gắn đúng SHA và không được suy ra từ analysis cũ.

## 16. Bài lab: sửa bug và chạy lại kịch bản

Sau khi xác định handler thiếu guard, triển khai logic xác minh context trước khi publish status.

### 16.1. Điều kiện chấp nhận kết quả

Một event được chấp nhận để cập nhật PR status khi:
- Analysis ID thuộc đúng repository và PR.
- Event khớp metadata của analysis đã submit.
- Analysis đã hoàn tất với trạng thái hợp lệ.
- Checked SHA khớp revision hiện hành.
- Merge SHA khớp nếu phân tích merge result.
- Generation là lần chạy hiện tại.
- Policy revision còn phù hợp.
- Event không bị duplicate hoặc out-of-order.
- Update được thực hiện nguyên tử.

### 16.2. Chạy lại kịch bản C1/C2

1. Reset fixture.
2. Submit C1 với generation 1.
3. Submit C2 với generation 2.
4. Hoàn tất C2 với PASSED.
5. Hoàn tất C1 với FAILED.
6. Kiểm tra PR status.
7. Kiểm tra status check SHA.
8. Kiểm tra analysis-9001 vẫn có lịch sử FAILED.
9. Kiểm tra analysis-9001 được đánh dấu stale/superseded.
10. Kiểm tra không có event nào ghi đè status của C2.

### 16.3. Kết quả mong đợi

| Đối tượng | Trạng thái mong đợi |
|---|---|
| PR current head | C2 |
| analysis-9001 | COMPLETED / Gate FAILED / STALE |
| analysis-9002 | COMPLETED / Gate PASSED / CURRENT |
| PR required status | PASSED cho C2 |
| Status check SHA | C2 hoặc checked merge SHA tương ứng |
| Lịch sử analysis | Giữ cả hai kết quả |
| Callback C1 đến muộn | Được lưu, không ghi đè C2 |

## 17. Bộ test cần có

Một fix chỉ xử lý một thứ tự callback chưa đủ. Hãy kiểm tra nhiều interleaving.

| Test case | Thứ tự event | Kết quả mong đợi |
|---|---|---|
| T1 | C1 hoàn tất trước C2 | C1 có thể cập nhật khi C1 còn current; C2 cập nhật sau |
| T2 | C2 hoàn tất trước C1 | C1 stale, không ghi đè C2 |
| T3 | C1 callback duplicate | Không tạo side effect lặp |
| T4 | RUNNING đến sau COMPLETED | Không lùi state |
| T5 | C2 push trong lúc C1 handler đang ghi | Compare-and-set ngăn stale write |
| T6 | Target branch tiến, merge SHA đổi | Merge result cũ stale |
| T7 | Cùng head SHA nhưng profile revision mới | Result policy cũ không đại diện nếu gate yêu cầu revision mới |
| T8 | Analysis error hoặc timeout | Không chuyển thành Passed |
| T9 | Analysis bị cancel rồi callback complete đến | Theo policy; không ghi status nếu đã superseded |
| T10 | Callback không có analysis ID hợp lệ | Reject/audit, không cập nhật PR |
| T11 | Event sai repository hoặc PR | Reject/audit |
| T12 | Hai analysis cùng generation do retry | Dedupe theo attempt/idempotency policy |

### 17.1. Kiểm thử property/invariant

Ngoài test case cụ thể, có thể kiểm tra các invariant:
- Required status luôn chỉ tham chiếu checked SHA được chấp nhận.
- Một result stale không thể thay đổi current PR status.
- Analysis history không bị ghi đè.
- Terminal state không lùi về non-terminal.
- Duplicate event không tạo duplicate side effect.
- Missing result không bao giờ tự biến thành Passed.

## 18. Điều tra kết quả thuộc commit cũ trong dashboard

Không phải lúc nào bug cũng nằm ở callback. Dashboard hoặc PR integration có thể truy vấn “latest completed analysis” thay vì “analysis cho current SHA”.

### 18.1. Truy vấn sai

Một truy vấn khái niệm:

~~~sql
SELECT *
FROM analyses
WHERE pull_request_id = :pr_id
ORDER BY completed_at DESC
LIMIT 1;
~~~

Truy vấn này chọn analysis hoàn tất gần nhất. Nó có thể trả về analysis của commit cũ nếu callback hoặc worker xử lý muộn.

### 18.2. Truy vấn theo context hiện hành

Cần xác định expected context trước, rồi lọc:
- PR ID.
- Current head SHA.
- Current merge SHA nếu có.
- Latest generation.
- Policy revision được yêu cầu.
- Analysis terminal và hợp lệ.

Không chỉ lọc theo completed_at. Thời điểm hoàn tất không xác định commit nào đang được review.

### 18.3. Hiển thị stale rõ ràng

Dashboard nên hiển thị:
- Commit được phân tích.
- Current PR head.
- Analysis ID.
- Run ID.
- Policy revision.
- Completed time.
- Current/stale/superseded marker.
- Lý do stale.

Điều này giúp reviewer nhận ra report cũ thay vì nhầm nó là kết quả hiện tại.

## 19. Quan sát và cảnh báo race condition

Có thể theo dõi:
- Tỷ lệ callback stale.
- Số status update bị từ chối do SHA mismatch.
- Số event duplicate.
- Số event out-of-order.
- Thời gian từ submit đến completion.
- Queue wait và execution duration.
- Số analysis đồng thời trên mỗi PR.
- Số lần status thay đổi sau khi analysis terminal.
- Số PR có current head nhưng chưa có analysis tương ứng.

Một tỷ lệ stale callback tăng có thể phản ánh workload queue dài hoặc developer push thường xuyên. Nó không nhất thiết là bug nếu hệ thống xử lý stale result đúng; tuy nhiên, có thể chỉ ra compute bị lãng phí hoặc debounce chưa phù hợp.

### 19.1. Log event update

Mỗi lần handler quyết định cập nhật hoặc bỏ qua result nên ghi:
- Event ID.
- Analysis ID.
- PR ID.
- Event head SHA và current head SHA.
- Generation event/current.
- Merge SHA event/current.
- Policy revision.
- Decision: applied, duplicate, stale, rejected.
- Reason code.
- Timestamp.

Không ghi secret hoặc source code vào log.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cập nhật PR chỉ bằng PR ID | Callback cũ ghi đè kết quả mới | Kiểm tra SHA và generation |
| Chọn latest theo completed_at | Chọn analysis của commit cũ | Lọc theo current context |
| Không lưu merge SHA | Dùng kết quả merge candidate cũ | Lưu source/target/merge SHA |
| Dùng timestamp làm thứ tự duy nhất | Event clock lệch hoặc đến sai thứ tự | Dùng generation/sequence |
| Không dedupe callback | Side effect hoặc status update lặp | Event ID/idempotency |
| Cho state lùi từ COMPLETED về RUNNING | Dashboard hiển thị pending sai | State transition guard |
| Cancel analysis cũ rồi bỏ guard | Callback sau cancel vẫn ghi status | Vẫn xác minh stale context |
| Polling và webhook có logic khác nhau | Hai đường cập nhật không nhất quán | Dùng chung result validator |
| Không gắn status với SHA | Required check áp dụng nhầm commit | Publish status theo checked SHA |
| Gộp Analysis Error với Gate Failed | Chẩn đoán sai và xử lý sai | Tách lifecycle và gate result |
| Xóa analysis cũ khi có commit mới | Mất audit evidence | Giữ lịch sử, đánh dấu stale |
| Không kiểm tra policy revision | Result theo rule cũ được coi là hiện hành | Kiểm tra config context |

## 21. Checklist hoàn thành bài thực hành

- [ ] Đã tạo fixture cho cùng một PR có hai commit.
- [ ] Đã submit hai analysis với ID và run ID riêng.
- [ ] Đã trì hoãn analysis C1.
- [ ] Đã cho analysis C2 hoàn tất trước C1.
- [ ] Đã quan sát callback C1 đến muộn.
- [ ] Đã tái hiện status bị ghi đè trong handler lỗi.
- [ ] Đã lưu event timeline và metadata.
- [ ] Đã phân biệt analysis state với quality gate result.
- [ ] Đã xác định current head SHA và generation.
- [ ] Đã kiểm tra merge SHA nếu dùng synthetic merge.
- [ ] Đã thêm guard để loại stale/superseded result.
- [ ] Đã xử lý callback duplicate và out-of-order.
- [ ] Đã bảo vệ state transition không lùi.
- [ ] Đã dùng compare-and-set hoặc cơ chế ghi nguyên tử.
- [ ] Đã gắn required status với checked SHA.
- [ ] Đã giữ lịch sử analysis cũ.
- [ ] Đã kiểm thử race C1/C2 sau khi sửa.
- [ ] Đã kiểm thử target branch update và policy revision change.
- [ ] Đã xác minh ERROR/PENDING/MISSING không trở thành Passed.
- [ ] Dashboard hiển thị stale result và lý do.
- [ ] Log có correlation ID và không chứa secret.

## 22. Tiêu chí nghiệm thu

Bài thực hành được xem là hoàn thành khi:
1. Kịch bản C1/C2 tái hiện được bug một cách lặp lại.
2. Có bằng chứng xác định callback cũ là nguyên nhân ghi đè.
3. Fix kiểm tra đúng repository, PR, commit/merge SHA và generation.
4. Callback cũ được lưu vào lịch sử nhưng không thay đổi required status của commit mới.
5. Callback duplicate và out-of-order không làm state lùi hoặc tạo side effect lặp.
6. Analysis Error, timeout và stale result được thể hiện riêng với Quality Gate Failed.
7. Bộ test race condition chạy ổn định và có thể tái hiện.
8. Status check cuối cùng gắn đúng SHA đang được kiểm tra.
9. Dashboard và log giải thích được vì sao một result được áp dụng hoặc bỏ qua.

Tái hiện trạng thái phân tích bất đồng bộ giúp nhóm nhìn thấy lỗi thứ tự event mà một lần chạy bình thường khó bộc lộ. Một analysis có thể đúng với commit mà nó đã kiểm tra nhưng đã cũ đối với PR hiện tại. Vì vậy, mỗi kết quả cần gắn với analysis ID, run ID, source/merge SHA, generation và policy revision; handler phải xác minh context trước khi cập nhật status. Giữ lịch sử để audit, đánh dấu result stale/superseded, xử lý callback idempotent và bảo vệ state transition sẽ ngăn kết quả cũ ghi đè bằng chứng mới.
